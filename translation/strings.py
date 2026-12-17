"""Static system-string catalog — FIXED, backend-authored text translated
ahead of time into supported languages (English/Telugu/Hindi), the same
way UI copy is localized.

This is deliberately NOT `translation/services.py`'s `TranslationService`.
That module translates arbitrary, unpredictable USER-GENERATED text via a
real provider (none configured here — it always honestly returns
"unavailable"). This module translates a small, finite, known set of
strings the backend itself controls (AI analysis explanations, notification
templates) — there's nothing to "provide," it's a lookup table, exactly
like `frontend/src/i18n/translations/*`.

NEVER put user-generated content in this catalog. If a caller needs to
translate a report/complaint description, use TranslationService instead —
and it will honestly say "unavailable" until a real provider exists.

Translations here were written directly for this project (not machine
translated) but have not been reviewed by a native-speaker linguist —
treat as a first pass appropriate for an MVP, not a final, professionally
verified localization. See docs/... multilingual documentation for status.
"""

from __future__ import annotations

SUPPORTED_LANGUAGES: tuple[str, ...] = ("en", "te", "hi", "ta", "kn", "mr", "ml")
DEFAULT_LANGUAGE = "en"

# ---------------------------------------------------------------------------
# AI analysis messages.
# Keys mirror ai_analysis/inference.py's _CLASS_TO_MESSAGE /
# _HUMAN_REVIEW_MESSAGE wording and the legacy mock-model compatibility key.
# If that English wording changes, update the "en" entry here too — the
# canonical AIAnalysis.message field is unaffected either way (this catalog
# only powers a *separate*, additive localized_message API field; see
# ai_analysis/serializers.py).
# ---------------------------------------------------------------------------

SYSTEM_STRINGS: dict[str, dict[str, str]] = {
    "ai_message.normal": {
        "en": (
            "No visible food-quality concern detected in this preliminary visual assessment. "
            "This result is NOT a scientific food-safety certification."
        ),
        "te": (
            "ఈ ప్రాథమిక దృశ్య మదింపులో ఎలాంటి కనిపించే ఆహార-నాణ్యత సమస్య కనుగొనబడలేదు. "
            "ఈ ఫలితం శాస్త్రీయ ఆహార-భద్రతా ధ్రువీకరణ కాదు."
        ),
        "hi": (
            "इस प्रारंभिक दृश्य आकलन में कोई दृश्य खाद्य-गुणवत्ता संबंधी चिंता नहीं पाई गई। "
            "यह परिणाम कोई वैज्ञानिक खाद्य-सुरक्षा प्रमाणन नहीं है।"
        ),
        "ta": "இந்த ஆரம்பக்கட்ட காட்சி மதிப்பீட்டில் உணவுத் தரக் கவலை எதுவும் தென்படவில்லை. இது அறிவியல் உணவுப் பாதுகாப்புச் சான்றிதழ் அல்ல.",
        "kn": "ಈ ಪ್ರಾಥಮಿಕ ದೃಶ್ಯ ಮೌಲ್ಯಮಾಪನದಲ್ಲಿ ಆಹಾರದ ಗುಣಮಟ್ಟದ ಬಗ್ಗೆ ಯಾವುದೇ ಗೋಚರ ಕಳವಳ ಕಂಡುಬಂದಿಲ್ಲ. ಇದು ವೈಜ್ಞಾನಿಕ ಆಹಾರ-ಸುರಕ್ಷತಾ ಪ್ರಮಾಣೀಕರಣವಲ್ಲ.",
        "mr": "या प्राथमिक दृश्य मूल्यांकनात अन्नाच्या गुणवत्तेबाबत कोणतीही दृश्य चिंता आढळली नाही. हा वैज्ञानिक अन्न-सुरक्षा दाखला नाही.",
        "ml": "ഈ പ്രാഥമിക ദൃശ്യ വിലയിരുത്തലിൽ ഭക്ഷണഗുണനിലവാരവുമായി ബന്ധപ്പെട്ട വ്യക്തമായ ആശങ്ക കണ്ടെത്തിയില്ല. ഇത് ശാസ്ത്രീയ ഭക്ഷ്യസുരക്ഷാ സർട്ടിഫിക്കേഷൻ അല്ല.",
    },
    "ai_message.spoilage_indicator": {
        "en": (
            "Possible visible signs consistent with spoilage were detected in this "
            "preliminary visual assessment. Human review is recommended. "
            "This result does NOT scientifically confirm food is unsafe."
        ),
        "te": (
            "ఈ ప్రాథమిక దృశ్య మదింపులో చెడిపోవడాన్ని సూచించే సాధ్యమైన దృశ్య సంకేతాలు కనుగొనబడ్డాయి. "
            "మానవ సమీక్ష సిఫారసు చేయబడింది. ఈ ఫలితం ఆహారం సురక్షితం కాదని శాస్త్రీయంగా నిర్ధారించదు."
        ),
        "hi": (
            "इस प्रारंभिक दृश्य आकलन में खराब होने से मेल खाने वाले संभावित दृश्य संकेत पाए गए हैं। "
            "मानव समीक्षा की सिफारिश की जाती है। "
            "यह परिणाम वैज्ञानिक रूप से पुष्टि नहीं करता कि भोजन असुरक्षित है।"
        ),
        "ta": "இந்த ஆரம்பக்கட்ட காட்சி மதிப்பீட்டில் கெட்டுப்போவதுடன் ஒத்திருக்கக்கூடிய அறிகுறிகள் தென்பட்டன. மனித மதிப்பாய்வு பரிந்துரைக்கப்படுகிறது. உணவு பாதுகாப்பற்றது என்பதை இது அறிவியல் ரீதியாக உறுதிப்படுத்தாது.",
        "kn": "ಈ ಪ್ರಾಥಮಿಕ ದೃಶ್ಯ ಮೌಲ್ಯಮಾಪನದಲ್ಲಿ ಹಾಳಾಗುವಿಕೆಗೆ ಹೊಂದಿಕೆಯಾಗುವ ಗೋಚರ ಲಕ್ಷಣಗಳು ಕಂಡುಬಂದಿವೆ. ಮಾನವ ಪರಿಶೀಲನೆ ಶಿಫಾರಸು ಮಾಡಲಾಗಿದೆ. ಆಹಾರ ಅಸುರಕ್ಷಿತವೆಂದು ಇದು ವೈಜ್ಞಾನಿಕವಾಗಿ ದೃಢಪಡಿಸುವುದಿಲ್ಲ.",
        "mr": "या प्राथमिक दृश्य मूल्यांकनात अन्न खराब होण्याशी सुसंगत अशी संभाव्य दृश्य चिन्हे आढळली. मानवी पुनरावलोकनाची शिफारस आहे. अन्न असुरक्षित असल्याचे हे वैज्ञानिकरीत्या सिद्ध करत नाही.",
        "ml": "ഈ പ്രാഥമിക ദൃശ്യ വിലയിരുത്തലിൽ ഭക്ഷണം കേടാകുന്നതുമായി പൊരുത്തപ്പെടുന്ന ലക്ഷണങ്ങൾ കണ്ടു. മനുഷ്യപരിശോധന ശുപാർശ ചെയ്യുന്നു. ഭക്ഷണം സുരക്ഷിതമല്ലെന്ന് ഇത് ശാസ്ത്രീയമായി സ്ഥിരീകരിക്കുന്നില്ല.",
    },
    "ai_message.mold_like_growth": {
        "en": (
            "Possible visible growth consistent with mold was detected in this "
            "preliminary visual assessment. Human review is recommended. "
            "This result does NOT scientifically confirm the presence of mold."
        ),
        "te": (
            "ఈ ప్రాథమిక దృశ్య మదింపులో బూజును పోలిన సాధ్యమైన దృశ్య పెరుగుదల కనుగొనబడింది. "
            "మానవ సమీక్ష సిఫారసు చేయబడింది. ఈ ఫలితం బూజు ఉనికిని శాస్త్రీయంగా నిర్ధారించదు."
        ),
        "hi": (
            "इस प्रारंभिक दृश्य आकलन में फफूंद से मेल खाने वाली संभावित दृश्य वृद्धि पाई गई है। "
            "मानव समीक्षा की सिफारिश की जाती है। "
            "यह परिणाम फफूंद की मौजूदगी की वैज्ञानिक पुष्टि नहीं करता।"
        ),
        "ta": "இந்த ஆரம்பக்கட்ட காட்சி மதிப்பீட்டில் பூஞ்சையை ஒத்த வளர்ச்சி தென்பட்டது. மனித மதிப்பாய்வு பரிந்துரைக்கப்படுகிறது. பூஞ்சை இருப்பதை இது அறிவியல் ரீதியாக உறுதிப்படுத்தாது.",
        "kn": "ಈ ಪ್ರಾಥಮಿಕ ದೃಶ್ಯ ಮೌಲ್ಯಮಾಪನದಲ್ಲಿ ಅಚ್ಚನ್ನು ಹೋಲುವ ಬೆಳವಣಿಗೆ ಕಂಡುಬಂದಿದೆ. ಮಾನವ ಪರಿಶೀಲನೆ ಶಿಫಾರಸು ಮಾಡಲಾಗಿದೆ. ಅಚ್ಚು ಇರುವಿಕೆಯನ್ನು ಇದು ವೈಜ್ಞಾನಿಕವಾಗಿ ದೃಢಪಡಿಸುವುದಿಲ್ಲ.",
        "mr": "या प्राथमिक दृश्य मूल्यांकनात बुरशीसारखी दिसणारी वाढ आढळली. मानवी पुनरावलोकनाची शिफारस आहे. बुरशीची उपस्थिती हे वैज्ञानिकरीत्या सिद्ध करत नाही.",
        "ml": "ഈ പ്രാഥമിക ദൃശ്യ വിലയിരുത്തലിൽ പൂപ്പലിനോട് സാമ്യമുള്ള വളർച്ച കണ്ടു. മനുഷ്യപരിശോധന ശുപാർശ ചെയ്യുന്നു. പൂപ്പലിന്റെ സാന്നിധ്യം ഇത് ശാസ്ത്രീയമായി സ്ഥിരീകരിക്കുന്നില്ല.",
    },
    "ai_message.human_review": {
        "en": (
            "The model could not produce a high-confidence result for this image. "
            "Human review is recommended. "
            "This result is NOT a scientific food-safety determination."
        ),
        "te": (
            "ఈ చిత్రానికి మోడల్ అధిక-విశ్వసనీయత ఫలితాన్ని ఇవ్వలేకపోయింది. "
            "మానవ సమీక్ష సిఫారసు చేయబడింది. ఈ ఫలితం శాస్త్రీయ ఆహార-భద్రతా నిర్ధారణ కాదు."
        ),
        "hi": (
            "मॉडल इस छवि के लिए उच्च-विश्वास परिणाम नहीं दे सका। "
            "मानव समीक्षा की सिफारिश की जाती है। "
            "यह परिणाम कोई वैज्ञानिक खाद्य-सुरक्षा निर्धारण नहीं है।"
        ),
        "ta": "இந்தப் படத்திற்கு நம்பகத்தன்மை அதிகமான முடிவை மாதிரியால் வழங்க முடியவில்லை. மனித மதிப்பாய்வு பரிந்துரைக்கப்படுகிறது. இது அறிவியல் உணவுப் பாதுகாப்பு முடிவு அல்ல.",
        "kn": "ಈ ಚಿತ್ರಕ್ಕೆ ಮಾದರಿಯು ಹೆಚ್ಚಿನ ವಿಶ್ವಾಸದ ಫಲಿತಾಂಶ ನೀಡಲಿಲ್ಲ. ಮಾನವ ಪರಿಶೀಲನೆ ಶಿಫಾರಸು ಮಾಡಲಾಗಿದೆ. ಇದು ವೈಜ್ಞಾನಿಕ ಆಹಾರ-ಸುರಕ್ಷತಾ ನಿರ್ಧಾರವಲ್ಲ.",
        "mr": "या प्रतिमेसाठी मॉडेल उच्च-विश्वासार्हतेचा निकाल देऊ शकले नाही. मानवी पुनरावलोकनाची शिफारस आहे. हा वैज्ञानिक अन्न-सुरक्षा निर्णय नाही.",
        "ml": "ഈ ചിത്രത്തിന് ഉയർന്ന ആത്മവിശ്വാസമുള്ള ഫലം നൽകാൻ മോഡലിന് കഴിഞ്ഞില്ല. മനുഷ്യപരിശോധന ശുപാർശ ചെയ്യുന്നു. ഇത് ശാസ്ത്രീയ ഭക്ഷ്യസുരക്ഷാ നിർണയം അല്ല.",
    },
    "ai_message.mock": {
        "en": (
            "This stored analysis was generated by a legacy placeholder model "
            "and is not a valid food-quality assessment. Please request human review."
        ),
        "te": (
            "ఈ పాత విశ్లేషణ నమూనా మోడల్‌తో రూపొందించబడింది; ఇది చెల్లుబాటు అయ్యే "
            "ఆహార-నాణ్యత మదింపు కాదు. దయచేసి మానవ సమీక్షను కోరండి."
        ),
        "hi": (
            "यह संग्रहीत विश्लेषण पुराने प्लेसहोल्डर मॉडल से बनाया गया था और "
            "मान्य खाद्य-गुणवत्ता आकलन नहीं है। कृपया मानव समीक्षा का अनुरोध करें।"
        ),
        "ta": "இந்தச் சேமிக்கப்பட்ட பகுப்பாய்வு பழைய மாற்று மாதிரியால் உருவாக்கப்பட்டது; இது சரியான உணவுத் தர மதிப்பீடு அல்ல. மனித மதிப்பாய்வைக் கோரவும்.",
        "kn": "ಈ ಸಂಗ್ರಹಿತ ವಿಶ್ಲೇಷಣೆ ಹಳೆಯ ಪ್ಲೇಸ್‌ಹೋಲ್ಡರ್ ಮಾದರಿಯಿಂದ ರಚಿಸಲಾಗಿದೆ; ಇದು ಮಾನ್ಯ ಆಹಾರ-ಗುಣಮಟ್ಟದ ಮೌಲ್ಯಮಾಪನವಲ್ಲ. ದಯವಿಟ್ಟು ಮಾನವ ಪರಿಶೀಲನೆ ಕೋರಿ.",
        "mr": "हे संग्रहित विश्लेषण जुन्या पर्यायी मॉडेलने तयार केले होते; हे वैध अन्न-गुणवत्ता मूल्यांकन नाही. कृपया मानवी पुनरावलोकनाची विनंती करा.",
        "ml": "ഈ സംഭരിച്ച വിശകലനം പഴയ പ്ലേസ്‌ഹോൾഡർ മോഡൽ സൃഷ്ടിച്ചതാണ്; ഇത് സാധുവായ ഭക്ഷ്യഗുണനിലവാര വിലയിരുത്തലല്ല. മനുഷ്യപരിശോധന അഭ്യർത്ഥിക്കുക.",
    },
    # ------------------------------------------------------------------
    # Notification event templates. {placeholders} filled by str.format()
    # at call time — see notifications/services.py.
    # ------------------------------------------------------------------
    "notification.report_submitted": {
        "en": 'A new food report "{title}" was submitted and needs review.',
        "te": '"{title}" అనే కొత్త ఆహార నివేదిక సమర్పించబడింది మరియు సమీక్ష అవసరం.',
        "hi": '"{title}" नामक एक नई खाद्य रिपोर्ट सबमिट की गई है और उसकी समीक्षा आवश्यक है।',
        "ta": '"{title}" என்ற புதிய உணவு அறிக்கை சமர்ப்பிக்கப்பட்டுள்ளது; மதிப்பாய்வு தேவை.',
        "kn": '"{title}" ಎಂಬ ಹೊಸ ಆಹಾರ ವರದಿ ಸಲ್ಲಿಸಲಾಗಿದೆ; ಪರಿಶೀಲನೆ ಅಗತ್ಯವಿದೆ.',
        "mr": '"{title}" हा नवीन अन्न अहवाल सादर केला आहे; पुनरावलोकन आवश्यक आहे.',
        "ml": '"{title}" എന്ന പുതിയ ഭക്ഷ്യ റിപ്പോർട്ട് സമർപ്പിച്ചു; അവലോകനം ആവശ്യമാണ്.',
    },
    "notification.ai_analysis_completed": {
        "en": 'AI analysis is ready for your report "{title}".',
        "te": 'మీ "{title}" నివేదిక కోసం AI విశ్లేషణ సిద్ధంగా ఉంది.',
        "hi": 'आपकी रिपोर्ट "{title}" के लिए एआई विश्लेषण तैयार है।',
        "ta": 'உங்கள் "{title}" அறிக்கைக்கான AI பகுப்பாய்வு தயாராக உள்ளது.',
        "kn": 'ನಿಮ್ಮ "{title}" ವರದಿಗಾಗಿ AI ವಿಶ್ಲೇಷಣೆ ಸಿದ್ಧವಾಗಿದೆ.',
        "mr": 'तुमच्या "{title}" अहवालासाठी AI विश्लेषण तयार आहे.',
        "ml": 'നിങ്ങളുടെ "{title}" റിപ്പോർട്ടിനായുള്ള AI വിശകലനം തയ്യാറാണ്.',
    },
    "notification.complaint_submitted": {
        "en": 'A new complaint "{title}" was submitted and needs review.',
        "te": '"{title}" అనే కొత్త ఫిర్యాదు సమర్పించబడింది మరియు సమీక్ష అవసరం.',
        "hi": '"{title}" नामक एक नई शिकायत दर्ज की गई है और उसकी समीक्षा आवश्यक है।',
        "ta": '"{title}" என்ற புதிய புகார் சமர்ப்பிக்கப்பட்டுள்ளது; மதிப்பாய்வு தேவை.',
        "kn": '"{title}" ಎಂಬ ಹೊಸ ದೂರು ಸಲ್ಲಿಸಲಾಗಿದೆ; ಪರಿಶೀಲನೆ ಅಗತ್ಯವಿದೆ.',
        "mr": '"{title}" ही नवीन तक्रार सादर केली आहे; पुनरावलोकन आवश्यक आहे.',
        "ml": '"{title}" എന്ന പുതിയ പരാതി സമർപ്പിച്ചു; അവലോകനം ആവശ്യമാണ്.',
    },
    "notification.complaint_status_changed": {
        "en": 'Your complaint "{title}" status changed to {status}.',
        "te": 'మీ "{title}" ఫిర్యాదు స్థితి {status}కి మారింది.',
        "hi": 'आपकी शिकायत "{title}" की स्थिति {status} में बदल गई है।',
        "ta": 'உங்கள் "{title}" புகாரின் நிலை {status} என மாற்றப்பட்டது.',
        "kn": 'ನಿಮ್ಮ "{title}" ದೂರಿನ ಸ್ಥಿತಿ {status} ಎಂದು ಬದಲಾಗಿದೆ.',
        "mr": 'तुमच्या "{title}" तक्रारीची स्थिती {status} अशी बदलली आहे.',
        "ml": 'നിങ്ങളുടെ "{title}" പരാതിയുടെ നില {status} ആയി മാറി.',
    },
    "notification.restaurant_responded": {
        "en": 'The restaurant responded to your complaint "{title}".',
        "te": 'మీ "{title}" ఫిర్యాదుకు రెస్టారెంట్ స్పందించింది.',
        "hi": 'रेस्तरां ने आपकी "{title}" शिकायत का जवाब दिया।',
        "ta": 'உங்கள் "{title}" புகாருக்கு உணவகம் பதிலளித்துள்ளது.',
        "kn": 'ನಿಮ್ಮ "{title}" ದೂರಿಗೆ ರೆಸ್ಟೋರೆಂಟ್ ಪ್ರತಿಕ್ರಿಯಿಸಿದೆ.',
        "mr": 'रेस्टॉरंटने तुमच्या "{title}" तक्रारीला प्रतिसाद दिला.',
        "ml": 'നിങ്ങളുടെ "{title}" പരാതിക്ക് റെസ്റ്റോറന്റ് മറുപടി നൽകി.',
    },
    "notification.escalation_created": {
        "en": 'An escalation was created for complaint "{title}".',
        "te": '"{title}" ఫిర్యాదుకు ఎస్కలేషన్ సృష్టించబడింది.',
        "hi": '"{title}" शिकायत के लिए एस्केलेशन बनाया गया।',
        "ta": '"{title}" புகாருக்கு மேல்முறையீடு உருவாக்கப்பட்டது.',
        "kn": '"{title}" ದೂರಿಗಾಗಿ ಎಸ್ಕಲೇಷನ್ ರಚಿಸಲಾಗಿದೆ.',
        "mr": '"{title}" तक्रारीसाठी एस्कलेशन तयार केले.',
        "ml": '"{title}" പരാതിക്കായി എസ്കലേഷൻ സൃഷ്ടിച്ചു.',
    },
    "notification.escalation_updated": {
        "en": 'The escalation for complaint "{title}" was updated.',
        "te": '"{title}" ఫిర్యాదుకు సంబంధించిన ఎస్కలేషన్ నవీకరించబడింది.',
        "hi": '"{title}" शिकायत का एस्केलेशन अपडेट किया गया।',
        "ta": '"{title}" புகாருக்கான மேல்முறையீடு புதுப்பிக்கப்பட்டது.',
        "kn": '"{title}" ದೂರಿನ ಎಸ್ಕಲೇಷನ್ ನವೀಕರಿಸಲಾಗಿದೆ.',
        "mr": '"{title}" तक्रारीचे एस्कलेशन अद्ययावत केले.',
        "ml": '"{title}" പരാതിയുടെ എസ്കലേഷൻ പുതുക്കി.',
    },
    "notification.feedback_submitted": {
        "en": 'Feedback for complaint "{title}" was received and is under review.',
        "te": '"{title}" ఫిర్యాదుపై అభిప్రాయం అందింది; సమీక్షలో ఉంది.',
        "hi": '"{title}" शिकायत पर प्रतिक्रिया प्राप्त हुई है और समीक्षा में है।',
        "ta": '"{title}" புகாருக்கான கருத்து பெறப்பட்டு மதிப்பாய்வில் உள்ளது.',
        "kn": '"{title}" ದೂರಿನ ಕುರಿತು ಪ್ರತಿಕ್ರಿಯೆ ಸ್ವೀಕರಿಸಲಾಗಿದೆ ಮತ್ತು ಪರಿಶೀಲನೆಯಲ್ಲಿದೆ.',
        "mr": '"{title}" तक्रारीवरील अभिप्राय मिळाला असून पुनरावलोकन सुरू आहे.',
        "ml": '"{title}" പരാതിക്കായുള്ള അഭിപ്രായം ലഭിച്ചു; അവലോകനത്തിലാണ്.',
    },
    "notification.feedback_approved": {
        "en": 'Your feedback for complaint "{title}" was approved and published.',
        "te": '"{title}" ఫిర్యాదుపై మీ అభిప్రాయం ఆమోదించబడి ప్రచురించబడింది.',
        "hi": '"{title}" शिकायत पर आपकी प्रतिक्रिया स्वीकृत करके प्रकाशित की गई।',
        "ta": '"{title}" புகாருக்கான உங்கள் கருத்து அங்கீகரிக்கப்பட்டு வெளியிடப்பட்டது.',
        "kn": '"{title}" ದೂರಿನ ಕುರಿತು ನಿಮ್ಮ ಪ್ರತಿಕ್ರಿಯೆ ಅನುಮೋದಿಸಿ ಪ್ರಕಟಿಸಲಾಗಿದೆ.',
        "mr": '"{title}" तक्रारीवरील तुमचा अभिप्राय मंजूर करून प्रकाशित केला.',
        "ml": '"{title}" പരാതിക്കായുള്ള നിങ്ങളുടെ അഭിപ്രായം അംഗീകരിച്ച് പ്രസിദ്ധീകരിച്ചു.',
    },
    "notification.feedback_rejected": {
        "en": 'Your feedback for complaint "{title}" was reviewed and not published.',
        "te": '"{title}" ఫిర్యాదుపై మీ అభిప్రాయాన్ని సమీక్షించారు; ప్రచురించలేదు.',
        "hi": '"{title}" शिकायत पर आपकी प्रतिक्रिया की समीक्षा की गई, लेकिन प्रकाशित नहीं की गई।',
        "ta": '"{title}" புகாருக்கான உங்கள் கருத்து மதிப்பாய்வு செய்யப்பட்டது; வெளியிடப்படவில்லை.',
        "kn": '"{title}" ದೂರಿನ ಕುರಿತು ನಿಮ್ಮ ಪ್ರತಿಕ್ರಿಯೆ ಪರಿಶೀಲಿಸಲಾಗಿದೆ; ಪ್ರಕಟಿಸಲಾಗಿಲ್ಲ.',
        "mr": '"{title}" तक्रारीवरील तुमचा अभिप्राय तपासला; तो प्रकाशित केला नाही.',
        "ml": '"{title}" പരാതിക്കായുള്ള നിങ്ങളുടെ അഭിപ്രായം അവലോകനം ചെയ്തു; പ്രസിദ്ധീകരിച്ചില്ല.',
    },
}


def translate_system_string(key: str, language: str, **format_kwargs: str) -> str:
    """Look up `key` and return it in `language`, falling back to English
    if the language is unsupported or that specific key has no entry for
    it yet (partial coverage is allowed — a missing translation must never
    surface as a blank string or a raw key name to a user).

    Raises KeyError only for a genuinely unknown key — that's a programmer
    error (a typo in a caller), not a translation-coverage gap, and should
    fail loudly rather than silently show nothing.
    """
    entry = SYSTEM_STRINGS[key]
    resolved_language = language if language in entry else DEFAULT_LANGUAGE
    template = entry.get(resolved_language, entry[DEFAULT_LANGUAGE])
    return template.format(**format_kwargs) if format_kwargs else template


def resolve_language(preferred_language: str | None) -> str:
    """Resolve a user's preferred language to a fully supported catalog language."""
    if preferred_language in SUPPORTED_LANGUAGES:
        return preferred_language
    return DEFAULT_LANGUAGE
