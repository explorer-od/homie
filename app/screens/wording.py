"""Wording catalog in English, Hindi and Marathi for phone screens (PHN-2, SCR-2)."""

from collections.abc import Mapping

LANGUAGES = ("en", "hi", "mr")

STRINGS: Mapping[str, Mapping[str, str]] = {
    "en": {
        "screen_today": "Today",
        "screen_ask": "Ask",
        "screen_inbox": "Inbox",
        "screen_abilities": "Abilities",
        "screen_home": "Home",
        "state_loading": "Loading...",
        "state_empty": "Nothing waiting right now.",
        "state_offline": "Offline. Reconnect before answering.",
        "state_error": "Something went wrong. Please try again.",
        "state_ready": "Ready",
        "can_undo": "Can be undone",
        "cannot_undo": "Cannot be undone",
        "yes_once": "Yes, once",
        "yes_until": "Yes, until later",
        "yes_always": "Yes, always",
        "no": "No",
        "claim": "Handle privately on my phone",
        "notify_approval_waiting": "Homie is waiting for your answer.",
        "notify_answer_ready": "Homie has an answer ready on your phone.",
        "notify_offline": "Homie phone page is offline.",
        "source_personal": "Personal",
        "source_family": "Family",
        "source_default": "Default",
    },
    "hi": {
        "screen_today": "आज",
        "screen_ask": "पूछें",
        "screen_inbox": "इनबॉक्स",
        "screen_abilities": "क्षमताएं",
        "screen_home": "घर",
        "state_loading": "लोड हो रहा है...",
        "state_empty": "अभी कुछ प्रतीक्षा में नहीं है।",
        "state_offline": "ऑफ़लाइन। उत्तर देने से पहले फिर जुड़ें।",
        "state_error": "कुछ गलत हुआ। कृपया फिर प्रयास करें।",
        "state_ready": "तैयार",
        "can_undo": "वापस लिया जा सकता है",
        "cannot_undo": "वापस नहीं लिया जा सकता",
        "yes_once": "हाँ, एक बार",
        "yes_until": "हाँ, कुछ समय के लिए",
        "yes_always": "हाँ, हमेशा",
        "no": "नहीं",
        "claim": "मेरे फ़ोन पर निजी रूप से संभालें",
        "notify_approval_waiting": "होमी आपके उत्तर की प्रतीक्षा कर रहा है।",
        "notify_answer_ready": "होमी का उत्तर आपके फ़ोन पर तैयार है।",
        "notify_offline": "होमी फ़ोन पेज ऑफ़लाइन है।",
        "source_personal": "व्यक्तिगत",
        "source_family": "परिवार",
        "source_default": "डिफ़ॉल्ट",
    },
    "mr": {
        "screen_today": "आज",
        "screen_ask": "विचारा",
        "screen_inbox": "इनबॉक्स",
        "screen_abilities": "क्षमता",
        "screen_home": "घर",
        "state_loading": "लोड होत आहे...",
        "state_empty": "सध्या काहीही प्रलंबित नाही.",
        "state_offline": "ऑफलाइन. उत्तर देण्यापूर्वी पुन्हा जोडा.",
        "state_error": "काहीतरी चुकले. कृपया पुन्हा प्रयत्न करा.",
        "state_ready": "तयार",
        "can_undo": "मागे घेता येते",
        "cannot_undo": "मागे घेता येत नाही",
        "yes_once": "हो, एकदाच",
        "yes_until": "हो, काही काळासाठी",
        "yes_always": "हो, नेहमी",
        "no": "नाही",
        "claim": "माझ्या फोनवर खाजगीरित्या हाताळा",
        "notify_approval_waiting": "होमी तुमच्या उत्तराची वाट पाहत आहे.",
        "notify_answer_ready": "होमीचे उत्तर तुमच्या फोनवर तयार आहे.",
        "notify_offline": "होमी फोन पेज ऑफलाइन आहे.",
        "source_personal": "वैयक्तिक",
        "source_family": "कुटुंब",
        "source_default": "डीफॉल्ट",
    },
}


def text_for(language: str, key: str) -> str:
    """Return the localized string for ``key``, falling back to English for unknown languages."""
    table = STRINGS.get(language, STRINGS["en"])
    return table[key]
