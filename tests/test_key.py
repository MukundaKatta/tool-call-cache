from tool_call_cache.key import KeyOptions, make_key


def test_make_key_is_deterministic():
    k1 = make_key("get_weather", ("NYC",), {"units": "F"})
    k2 = make_key("get_weather", ("NYC",), {"units": "F"})
    assert k1 == k2


def test_make_key_changes_on_tool_name():
    k1 = make_key("get_weather", ("NYC",), {})
    k2 = make_key("get_forecast", ("NYC",), {})
    assert k1 != k2


def test_make_key_invariant_to_kwarg_order():
    k1 = make_key("t", (), {"a": 1, "b": 2})
    k2 = make_key("t", (), {"b": 2, "a": 1})
    assert k1 == k2


def test_make_key_invariant_to_nested_dict_order():
    k1 = make_key("t", ({"filter": {"a": 1, "b": 2}},), {})
    k2 = make_key("t", ({"filter": {"b": 2, "a": 1}},), {})
    assert k1 == k2


def test_make_key_respects_ignore_kwargs():
    opts = KeyOptions(ignore_kwargs=("request_id",))
    k1 = make_key("t", (), {"x": 1, "request_id": "r1"}, opts)
    k2 = make_key("t", (), {"x": 1, "request_id": "r2"}, opts)
    assert k1 == k2


def test_make_key_distinguishes_when_ignore_not_set():
    k1 = make_key("t", (), {"x": 1, "request_id": "r1"})
    k2 = make_key("t", (), {"x": 1, "request_id": "r2"})
    assert k1 != k2


def test_make_key_args_as_set_normalizes_order():
    opts = KeyOptions(args_as_set_positions=(0,))
    k1 = make_key("t", (["a", "b", "c"],), {}, opts)
    k2 = make_key("t", (["c", "a", "b"],), {}, opts)
    assert k1 == k2


def test_make_key_string_normalizer():
    opts = KeyOptions(normalize_strings_with=str.lower)
    k1 = make_key("t", ("NYC",), {}, opts)
    k2 = make_key("t", ("nyc",), {}, opts)
    assert k1 == k2


def test_make_key_handles_non_json_serializable_via_repr_default():
    class Custom:
        def __repr__(self) -> str:
            return "Custom()"

    # Should not raise; falls back to repr via json default.
    k = make_key("t", (Custom(),), {})
    assert isinstance(k, str) and len(k) == 64


def test_make_key_returns_64char_hex():
    k = make_key("t", (), {})
    assert len(k) == 64
    int(k, 16)  # parses as hex
