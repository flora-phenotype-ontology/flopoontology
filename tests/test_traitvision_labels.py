"""The finer classes of FLOPO 2026-12-24 keep the trait-vision label of the class they were split from."""
import pytest

from flopo2.traitvision import labels, labels_extra, labels_v6


def _row(entity, label, value="", attr="PATO_0000052", text="", negated="0"):
    return {"entity": entity, "attr": attr, "values": value, "operator": "", "negated": negated,
            "frequency": "", "qlabel": label, "text": text or label}


@pytest.mark.parametrize("entity,label,expected", [
    ("stem", "hirtellous", ("stem_hair", "hairy")),
    ("leaf", "glabrous to tomentellous", ("leaf_hair", "hairy")),
    ("leaf lamina", "pilosulous", ("leaf_hair", "hairy")),
    ("stem", "villosulous", ("stem_hair", "hairy")),
    ("fruit", "subcylindrical", ("fruit_shape", "elongate")),
    ("whole plant", "twining", ("posture", "climbing")),
    ("whole plant", "lianescent", ("posture", "climbing")),
])
def test_finer_words_in_both_builders(entity, label, expected):
    assert expected in labels_extra.classes(_row(entity, label))
    assert expected in labels_v6.classes(entity, label, label, False, False)


@pytest.mark.parametrize("entity,value,text,expected", [
    ("leaf margin", "FLOPO_0991424", "denticulate", ("leaf_margin", "toothed")),
    ("leaf", "FLOPO_0991417", "odd-pinnate", ("leaf_complexity", "compound")),
    ("leaf", "FLOPO_0991438", "even-pinnate", ("leaf_complexity", "compound")),
    ("whole plant", "FLOPO_0991412", "liana", ("habit", "climber")),
    ("inflorescence", "FLOPO_0991425", "the highest order dichasial", ("inflorescence", "cyme")),
])
def test_finer_values(entity, value, text, expected):
    assert expected in labels.classes(_row(entity, text, value, text=text), {})


def test_negated_finer_word_gives_no_label():
    assert labels_extra.classes(_row("stem", "hirtellous", negated="1")) == []
    assert labels.classes(_row("leaf", "denticulate", "FLOPO_0991424", negated="1"), {}) == []
