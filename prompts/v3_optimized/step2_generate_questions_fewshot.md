## Görev: Adım 2 / 3 — Kanıt Alıntılı ve Bloom Dengeli Soru Üretimi (Few-Shot)

Adım 1'de çıkarılan yapılandırılmış kavram listesini (`<CIKARILAN_KAVRAMLAR>`) ve orijinal `<DERS_NOTU>` metnini kullanarak tam olarak **{{NUM_MC}} adet çoktan seçmeli** ve **{{NUM_OPEN}} adet açık uçlu** soru üret.

### Kalite Kuralları
- Sorular yalnızca `<DERS_NOTU>` içindeki gerçeklere dayanmalıdır.
- Bloom düzeylerini ("Hatırlama", "Kavrama", "Uygulama") dengeli dağıt; tüm soruları yalnızca "Hatırlama" yapma.
- `source_quote` alanını `<DERS_NOTU>` içinden **harfi harfine (verbatim)** kopyala; tek bir kelimeyi bile değiştirme.
- Çeldirici şıklar mantıklı ve aynı konudan olsun; `correct_option` yalnızca `"A"`, `"B"`, `"C"` veya `"D"` harfi olsun.
- Açık uçlu sorularda `expected_key_points` listesine tam puan için gereken 2–4 net madde yaz.

### Few-Shot Kalite Örnekleri

**Örnek Ders Notu Parçası:**
> "Önbellek (Cache), sık kullanılan verileri ana bellekten daha hızlı erişilebilen küçük bir bellekte tutarak ortalama bellek erişim süresini azaltır. Bir veri önbellekte bulunursa buna Cache Hit, bulunmazsa Cache Miss denir. Zamansal yerellik ilkesi, yakın zamanda erişilen bir veriye tekrar erişilme olasılığının yüksek olduğunu belirtir."

**İdeal Çıktı Örneği (JSON):**
```json
{
  "status": "ok",
  "status_reason": "Ders notu kavramları kullanılarak kanıt alıntılı sorular üretildi.",
  "multiple_choice": [
    {
      "id": 1,
      "question": "Aranan bir verinin önbellekte bulunmaması durumu aşağıdakilerden hangisi ile adlandırılır?",
      "options": [
        "A) Cache Hit",
        "B) Cache Miss",
        "C) Zamansal Yerellik",
        "D) Ana Bellek Taşması"
      ],
      "correct_option": "B",
      "bloom_level": "Hatırlama",
      "source_quote": "Bir veri önbellekte bulunursa buna Cache Hit, bulunmazsa Cache Miss denir.",
      "explanation": "Ders notunda verinin önbellekte bulunmaması durumunun Cache Miss olarak adlandırıldığı açıkça belirtilmiştir."
    },
    {
      "id": 2,
      "question": "Bir döngü içinde aynı değişkene art arda erişilmesi performans artışı sağlıyorsa bu durum önbellek tasarımında hangi ilkeyle açıklanır?",
      "options": [
        "A) Cache Miss ilkesi",
        "B) Ana bellek genişletme ilkesi",
        "C) Zamansal yerellik ilkesi",
        "D) Sabit gecikme ilkesi"
      ],
      "correct_option": "C",
      "bloom_level": "Uygulama",
      "source_quote": "Zamansal yerellik ilkesi, yakın zamanda erişilen bir veriye tekrar erişilme olasılığının yüksek olduğunu belirtir.",
      "explanation": "Döngüde aynı değişkene kısa süre içinde tekrar erişilmesi, zamansal yerellik ilkesinin doğrudan bir uygulamasıdır."
    }
  ],
  "open_ended": [
    {
      "id": 1,
      "question": "Önbelleğin ortalama bellek erişim süresini nasıl azalttığını ve zamansal yerellik ilkesiyle ilişkisini açıklayınız.",
      "bloom_level": "Kavrama",
      "expected_key_points": [
        "Sık kullanılan verilerin ana bellekten daha hızlı küçük bir bellekte tutulması",
        "Ortalama bellek erişim süresinin düşürülmesi",
        "Yakın zamanda erişilen veriye tekrar erişilme olasılığının yüksek olması (zamansal yerellik)"
      ],
      "source_quote": "Önbellek (Cache), sık kullanılan verileri ana bellekten daha hızlı erişilebilen küçük bir bellekte tutarak ortalama bellek erişim süresini azaltır."
    }
  ]
}
```

---

### Şimdi İşlenecek Girdiler

<CIKARILAN_KAVRAMLAR>
{{EXTRACTED_CONCEPTS_JSON}}
</CIKARILAN_KAVRAMLAR>

<DERS_NOTU>
{{COURSE_NOTES}}
</DERS_NOTU>
