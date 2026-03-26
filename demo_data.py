"""
demo_data.py — Sample review data for demo/testing without live scraping.

Provides realistic review dicts so the pipeline can be demonstrated
end-to-end even when the target site blocks automated requests.
"""

SAMPLE_REVIEWS = [
    {
        "review_id": "demo_001",
        "author": "AudioPhile92",
        "date": "March 15, 2024",
        "rating": 5.0,
        "review_title": "Best noise canceling headphones I've ever owned",
        "review_text_raw": (
            "I've been using these Sony WH-1000XM5 headphones for about three months now "
            "and they are absolutely incredible. The noise cancellation is on another level - "
            "I use them during my daily commute on the subway and I literally cannot hear "
            "anything around me. The sound quality is rich and detailed, with deep bass that "
            "doesn't overpower the mids and highs. Battery life is outstanding, I charge them "
            "once a week with daily use of about 4-5 hours. The carrying case is compact and "
            "the headphones fold flat which is great for travel. Extremely comfortable even "
            "during long listening sessions. Worth every penny. Highly recommend!"
        ),
        "verified_purchase": True,
    },
    {
        "review_id": "demo_002",
        "author": "TechReviewer_Jane",
        "date": "February 28, 2024",
        "rating": 4.0,
        "review_title": "Great but not perfect",
        "review_text_raw": (
            "Sound quality is excellent and the ANC is among the best in the market. "
            "My only complaints are: 1) The touch controls on the ear cups are sometimes "
            "too sensitive - I accidentally pause my music when adjusting the fit. "
            "2) The multipoint connection works but switching between devices isn't as "
            "seamless as I'd like. 3) They don't fold into a compact shape like the XM4 did. "
            "Overall still a great purchase, just not a massive upgrade if you already own XM4s."
        ),
        "verified_purchase": True,
    },
    {
        "review_id": "demo_003",
        "author": "BudgetBuyer",
        "date": "January 10, 2024",
        "rating": 2.0,
        "review_title": "Overpriced for what you get",
        "review_text_raw": (
            "I returned these after a week. For $350+ I expected perfection but got several "
            "issues. The headband creaks when I move my head. The call quality is mediocre at "
            "best - people on the other end complained they could barely hear me in windy "
            "conditions. The app is bloated and constantly wants me to create an account. "
            "I switched to a competitor brand at half the price and I'm much happier. "
            "Save your money."
        ),
        "verified_purchase": True,
    },
    {
        "review_id": "demo_004",
        "author": "MusicLover_K",
        "date": "March 1, 2024",
        "rating": 5.0,
        "review_title": "Perfect for work from home",
        "review_text_raw": (
            "Working from home with two kids and a dog, these headphones are a lifesaver. "
            "I put them on and the world disappears. Crystal clear audio on Teams and Zoom "
            "calls. My colleagues don't hear any background noise from my end. "
            "The 30-hour battery life means I only charge on weekends. "
            "Comfortable enough to wear for 8+ hour workdays. Best investment for remote work."
        ),
        "verified_purchase": True,
    },
    {
        "review_id": "demo_005",
        "author": "CasualListener",
        "date": "December 20, 2023",
        "rating": 3.0,
        "review_title": "Good headphones but comfort issues",
        "review_text_raw": (
            "Audio quality and noise cancellation are top tier, no complaints there. "
            "However, I have a larger head and after about 2 hours the clamping force "
            "becomes uncomfortable. The ear pads also make my ears warm. "
            "I wish Sony offered different size options. If they fit your head well, "
            "these are probably 5 stars. For me, it's a 3 because I can't use them "
            "for extended periods."
        ),
        "verified_purchase": False,
    },
    {
        "review_id": "demo_006",
        "author": "FrequentFlyer_M",
        "date": "February 14, 2024",
        "rating": 5.0,
        "review_title": "A must-have for air travel",
        "review_text_raw": (
            "I fly 2-3 times a month for work and these headphones have transformed my "
            "travel experience. The ANC completely blocks out engine noise on planes. "
            "The quick attention mode is brilliant - just cover the right ear cup to hear "
            "announcements. Bluetooth multipoint lets me stay connected to my phone and "
            "laptop simultaneously. The case is airline-seat-pocket friendly. "
            "After using Bose QC45s for years, the Sony XM5 is a clear upgrade in every way."
        ),
        "verified_purchase": True,
    },
    {
        "review_id": "demo_007",
        "author": "QualitySkeptic",
        "date": "January 5, 2024",
        "rating": 1.0,
        "review_title": "Broke after 2 months",
        "review_text_raw": (
            "Left ear cup stopped working after exactly 2 months. No physical damage, "
            "just woke up one morning and only the right side produces sound. "
            "Sony support was unhelpful and wanted me to ship them in for 'evaluation' "
            "which could take 4-6 weeks. For a $350 product I expect better build quality "
            "and customer service. Going back to wired headphones."
        ),
        "verified_purchase": True,
    },
    {
        "review_id": "demo_008",
        "author": "StudentSam",
        "date": "March 8, 2024",
        "rating": 4.0,
        "review_title": "Great for studying in noisy environments",
        "review_text_raw": (
            "I use these in the university library and coffee shops. The noise cancellation "
            "helps me focus during study sessions. Sound quality is great for music and "
            "podcasts during breaks. The only downside is the price - as a student this was "
            "a big purchase. But the focus improvement has genuinely helped my grades. "
            "Would have given 5 stars if they were $50 cheaper."
        ),
        "verified_purchase": True,
    },
]
