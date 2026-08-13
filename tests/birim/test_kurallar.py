from akilli_kasa.domain.kurallar import KuralHedefi, kurallari_uygula


def test_oncelik_stop_ve_audit() -> None:
    hedef = KuralHedefi("Ornek Market", kaynak_turu="whatsapp")
    kurallar = [
        {
            "id": 2,
            "oncelik": 20,
            "aktif": True,
            "kosullar": [{"tur": "aciklama_icerir", "deger": "Market"}],
            "eylemler": [{"tur": "kategori_ata", "deger": 4}],
        },
        {
            "id": 1,
            "oncelik": 10,
            "aktif": True,
            "stop_processing": True,
            "kosullar": [{"tur": "kaynak_turu", "deger": "whatsapp"}],
            "eylemler": [{"tur": "raporlama_disi", "deger": True}],
        },
    ]
    audit = kurallari_uygula(hedef, kurallar)
    assert hedef.raporlama_disi and hedef.kategori_id is None
    assert [x["kural_id"] for x in audit] == [1]
