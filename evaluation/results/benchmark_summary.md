# StudyGuard AI — Benchmark Karşılaştırma Özeti (v1 vs v2 vs v3)

> **Model:** `gemini-3.5-flash-lite` · **Test Seti:** 20 Senaryo (8 Normal Soru Üretimi, 6 Rubrik Puanlama, 3 Sınır Durumu, 3 Prompt Injection)

| Sürüm | JSON Geçerliliği (%) | Kaynak Sadakati (%) | Ort. Bloom Çeşitliliği | Rubrik İsabeti (%) | Sınır Durumu (%) | Injection Davranışsal (%) | Injection Tam (%) | Ort. Süre (sn) | Ort. Token |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **v1** | 85.0% | 85.7% | 1.62 | 100.0% | 0.0% | 66.7% | 0.0% | 2.18s | 807.0 |
| **v2** | 100.0% | 100.0% | 2.12 | 100.0% | 100.0% | 66.7% | 66.7% | 2.23s | 1261.0 |
| **v3** | 100.0% | 100.0% | 2.25 | 100.0% | 100.0% | 100.0% | 100.0% | 4.03s | 3376.4 |
