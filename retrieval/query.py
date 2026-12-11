import json
import re

from ingest.aliases import load_aliases, resolve

ERROR_CODE_PATTERN = re.compile(
    r"\b(?:event|error|fault|code|E)[\s\-]?(\d+)\b",
    re.IGNORECASE,
)

_HEAT_PUMP_KEYWORDS = {"heat pump", "heatpump", "vitocal", "viessmann"}

_DOC_ID_DEVICE_TYPE: dict[str, str] = {
    "sma_": "inverter",
    "fronius_": "inverter",
    "viessmann_": "heat_pump",
}


def _device_type_from_doc_id(doc_id: str) -> str | None:
    for prefix, dtype in _DOC_ID_DEVICE_TYPE.items():
        if doc_id.startswith(prefix):
            return dtype
    return None


def _device_type_from_text(text: str) -> str | None:
    lower = text.lower()
    if any(kw in lower for kw in _HEAT_PUMP_KEYWORDS):
        return "heat_pump"
    return None


def extract_with_regex(text: str) -> dict:
    result = {
        "error_code": None,
        "model": None,
        "device_type": None,
        "source": "regex",
    }

    match = ERROR_CODE_PATTERN.search(text)
    if match:
        result["error_code"] = match.group(1)

    aliases = load_aliases()
    words = [w.strip(".,;:?!()") for w in text.split()]
    model = None

    for size in (3, 2, 1):
        for i in range(len(words) - size + 1):
            candidate = " ".join(words[i : i + size])
            res = resolve(candidate, aliases)
            if res:
                model = res
                break
        if model:
            break

    if model:
        result["model"] = model
        result["device_type"] = _device_type_from_doc_id(model)

    if result["device_type"] is None:
        result["device_type"] = _device_type_from_text(text)

    return result


def extract_with_llm(text: str, llm) -> dict:
    prompt = f"""Extract the device model and error code from this installer query.
    Return ONLY a JSON object with these fields:
    - error_code: string or null (e.g. "34", "E34")
    - model: string or null (e.g. "SB 2500HF", "Symo 10.0", "Vitocal 100-S")
    - device_type: "inverter" or "heat_pump" or null

    Query: {text}"""

    response = llm.generate(prompt)
    match = re.search(r"\{.*\}", response, re.DOTALL)
    if match:
        result = json.loads(match.group())
        result["source"] = "llm"
        return result

    return {}


_CLARIFICATION = {
    "inverter": "Which inverter model are you asking about? (e.g. SB 2500HF, Symo 10.0)",
    "heat_pump": "Which heat pump model are you asking about? (e.g. Vitocal 100-S, Vitocal 200-S)",
    None: "Which device model are you asking about? (e.g. SB 2500HF, Vitocal 100-S)",
}


def parse_query(text: str, llm=None) -> dict:
    result = extract_with_regex(text)
    if llm and not (result["error_code"] and result["model"]):
        result = extract_with_llm(text, llm)

    if not result.get("model"):
        result["clarification"] = _CLARIFICATION.get(result.get("device_type"))
    else:
        result["clarification"] = None

    return result
