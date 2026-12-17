@pytest.mark.parametrize("value", ["-", "NA", "", "  ", None, "待補"])
def test_missing_markers_become_nan(value):
    assert math.isnan(clean.to_number(value))


def test_numbers_and_commas():
    assert clean.to_number("1,062") == 1062.0
    assert clean.to_number(7.5) == 7.5


def test_unparseable_value_raises():
    # 失敗情境：不能把奇怪的字默默變成 0
    with pytest.raises(ValueError):
        clean.to_number("約三百")
        


