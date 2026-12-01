from api.model_service import NORMAL, predict_proba


def kayit(**degerler):
    """Normal değerlerle bir kayıt oluşturur, verilen sensörleri değiştirir."""
    row = {s: NORMAL[s]["mean"] for s in NORMAL}
    row.update(degerler)
    return row


def test_bos_tampon_ariza_yok():
    assert predict_proba([])["none"] == 1.0


def test_normal_degerler_ariza_yok():
    probs = predict_proba([kayit() for _ in range(5)])
    assert probs["none"] == 1.0


def test_yuksek_titresim_comp4():
    yuksek = NORMAL["vibration"]["mean"] + 3 * NORMAL["vibration"]["std"]
    probs = predict_proba([kayit(vibration=yuksek) for _ in range(3)])
    assert max(probs, key=probs.get) == "comp4"


def test_dusuk_devir_comp2():
    dusuk = NORMAL["rotate"]["mean"] - 3 * NORMAL["rotate"]["std"]
    probs = predict_proba([kayit(rotate=dusuk) for _ in range(3)])
    assert max(probs, key=probs.get) == "comp2"


def test_olasiliklar_toplami_bir():
    asiri = kayit(
        volt=NORMAL["volt"]["mean"] + 5 * NORMAL["volt"]["std"],
        vibration=NORMAL["vibration"]["mean"] + 5 * NORMAL["vibration"]["std"],
    )
    probs = predict_proba([asiri] * 3)
    assert abs(sum(probs.values()) - 1.0) < 1e-9