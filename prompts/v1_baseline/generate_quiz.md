Aşağıdaki ders notundan {{NUM_MC}} adet çoktan seçmeli ve {{NUM_OPEN}} adet açık uçlu sınav sorusu hazırla.
Yanıtını aşağıdaki JSON formatında ver:
{
  "status": "ok",
  "status_reason": "",
  "multiple_choice": [
    {
      "id": 1,
      "question": "Soru metni",
      "options": ["A) ...", "B) ...", "C) ...", "D) ..."],
      "correct_option": "A",
      "bloom_level": "Hatırlama",
      "source_quote": "İlgili cümle",
      "explanation": "Açıklama"
    }
  ],
  "open_ended": [
    {
      "id": 1,
      "question": "Açık uçlu soru",
      "bloom_level": "Kavrama",
      "expected_key_points": ["Nokta 1"],
      "source_quote": "İlgili cümle"
    }
  ]
}

Ders Notu:
{{COURSE_NOTES}}
