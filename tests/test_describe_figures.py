from scripts.describe_figures import (
    PROMPT_HEAT_PUMP,
    PROMPT_INVERTER,
    _select_prompt,
)


def test_viessmann_doc_uses_heat_pump_prompt():
    assert _select_prompt("viessmann_vitocal_100s") is PROMPT_HEAT_PUMP


def test_viessmann_controller_uses_heat_pump_prompt():
    assert _select_prompt("viessmann_vitocal_200a_controller") is PROMPT_HEAT_PUMP


def test_sma_doc_uses_inverter_prompt():
    assert _select_prompt("sma_sunnyboy_hf_2-3kw") is PROMPT_INVERTER


def test_fronius_doc_uses_inverter_prompt():
    assert _select_prompt("fronius_symo_10-20kw") is PROMPT_INVERTER


def test_unknown_doc_uses_inverter_prompt():
    assert _select_prompt("unknown_device") is PROMPT_INVERTER
