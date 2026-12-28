"""How Vietnamese programs from before Unicode arranged their letters. Checked against the tables of UniKey and glibc.

TCVN3 (.VnTime): a Vietnamese letter in the place of a Western one. Capitals with a tone need the font whose name ends in H.
VNI (VNI-Times): most tones are letters of their own, drawn over the one before.
"""
import unicodedata as ud

TCVN3 = {letter: code for letter, code in zip("àảãáạăằẳẵắặâầẩẫấậèẻẽéẹêềểễếệìỉĩíịòỏõóọôồổỗốộơờởỡớợùủũúụưừửữứựỳỷỹýỵđĂÂÊÔƠƯĐ", bytes.fromhex(
    "B5B6B7B8B9A8BBBCBDBEC6A9C7C8C9CACBCCCECFD0D1AAD2D3D4D5D6D7D8DCDDDEDFE1E2E3E4ABE5E6E7E8E9ACEAEBECEDEEEFF1F2F3F4ADF5F6F7F8F9FAFBFCFDFEAEA1A2A3A4A5A6A7"))}
VNI_LETTERS = dict(zip("íìỉĩịơưđỵ", "íìæóòôöñî"))
VNI_TONES = {"o\u0301": "ù", "o\u0300": "ø", "o\u0309": "û", "o\u0303": "õ", "o\u0323": "ï",                  # over a e o u y ơ ư
             "ă": "ê", "ắ": "é", "ằ": "è", "ẳ": "ú", "ẵ": "ü", "ặ": "ë",                                    # over a
             "â": "â", "ấ": "á", "ầ": "à", "ẩ": "å", "ẫ": "ã", "ậ": "ä"}                                    # over a e o


def tcvn3(text):
    """The text as a program for .VnTime keeps it. Capitals with a tone become small letters."""
    return bytes(TCVN3.get(ch) or TCVN3.get(ch.lower()) or ord(ch) for ch in ud.normalize("NFC", text))


def vni(text):
    """The text as a program for VNI-Times keeps it."""
    out = ""
    for ch in ud.normalize("NFC", text):
        change = str.upper if ch.isupper() else str.lower
        if whole := VNI_LETTERS.get(ch.lower()):
            out += change(whole)
            continue
        base, *marks = ud.normalize("NFD", ch)
        horn = "\u031b" in marks
        marks = [m for m in marks if m != "\u031b"]
        out += change(VNI_LETTERS["ơ" if base in "oO" else "ư"]) if horn else base
        if marks:
            shape = [m for m in marks if m in "\u0306\u0302"]
            tone = ud.normalize("NFC", ("a" if shape else "o") + "".join(marks)) if shape else "o" + marks[0]
            out += change(VNI_TONES[tone])
    return out.encode("cp1252")
