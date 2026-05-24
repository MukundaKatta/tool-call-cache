from tool_call_cache.canon import canon_args


def test_canon_handles_empty_inputs():
    assert canon_args((), {}) == {"args": [], "kwargs": []}


def test_canon_sorts_dict_keys_recursively():
    a = canon_args(({"b": 1, "a": {"y": 2, "x": 1}},), {})
    b = canon_args(({"a": {"x": 1, "y": 2}, "b": 1},), {})
    assert a == b


def test_canon_sorts_kwargs():
    a = canon_args((), {"b": 1, "a": 2})
    b = canon_args((), {"a": 2, "b": 1})
    assert a == b
    assert [pair[0] for pair in a["kwargs"]] == ["a", "b"]


def test_canon_ignores_specified_kwargs():
    a = canon_args((), {"city": "NYC", "request_id": "r1"}, ignore_kwargs=["request_id"])
    b = canon_args((), {"city": "NYC", "request_id": "r2"}, ignore_kwargs=["request_id"])
    assert a == b
    assert a["kwargs"] == [["city", "NYC"]]


def test_canon_args_as_set_positions_normalizes_list_order():
    a = canon_args((["b", "a", "c"],), {}, args_as_set_positions=[0])
    b = canon_args((["c", "a", "b"],), {}, args_as_set_positions=[0])
    assert a == b


def test_canon_string_normalizer_applies_to_strings_only():
    a = canon_args(("NYC",), {"units": "F"}, normalize_strings_with=str.lower)
    b = canon_args(("nyc",), {"units": "f"}, normalize_strings_with=str.lower)
    assert a == b


def test_canon_does_not_strip_whitespace_by_default():
    a = canon_args(("NYC",), {})
    b = canon_args(("NYC ",), {})
    assert a != b  # caller-controlled normalization


def test_canon_handles_nested_dict_in_kwarg():
    a = canon_args((), {"filter": {"z": 1, "a": 2}})
    b = canon_args((), {"filter": {"a": 2, "z": 1}})
    assert a == b


def test_canon_treats_none_distinctly_from_missing():
    a = canon_args((), {"x": None})
    b = canon_args((), {})
    assert a != b


def test_canon_set_input_becomes_sorted_list():
    out = canon_args(({"a", "c", "b"},), {})
    # First positional is a sorted list now.
    assert out["args"][0] == ["a", "b", "c"]


def test_canon_set_with_non_orderable_items_falls_back_to_repr():
    # Sets of mixed types are not totally ordered in Python 3; the canon
    # function must not crash.
    out = canon_args(({1, "a"},), {})
    assert isinstance(out["args"][0], list)
    assert len(out["args"][0]) == 2
