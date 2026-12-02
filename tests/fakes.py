"""Fake LLM + fake HTTP so the whole pipeline can be exercised offline."""
import json


class FakeLLM:
    """Returns canned but realistic JSON depending on which prompt it receives."""
    def __init__(self):
        self.calls = []

    def chat(self, model, system, user, *, max_tokens=0, web=False, temperature=None):
        self.calls.append(system[:40])
        if "head of content strategy" in system:
            return json.dumps([{"series": "test_du_chef", "working_title": "Safran: le test du verre d'eau", "product": "safran",
                                "angle": "x", "claim_risk": "medium", "virality": 8, "feasibility": 8, "season_fit": 2,
                                "hooks": [{"fr": "Ton safran est faux ?", "ary": "الزعفران ديالك مزور؟"}]}]), []
        if "scriptwriter" in system:
            return json.dumps(SCRIPT), []
        if "fact-checker" in system:
            return json.dumps({"verdict": "pass", "claims": [{"scene": 2, "claim": "c", "status": "supported", "note": "ok"}],
                               "issues": [], "fixes": [], "required_disclaimer": ""}), [{"url": "https://example.org/src"}]
        if "REFERENCE for the chef" in system:
            n = len(json.loads(user)["lines"])
            return json.dumps({"fr": [f"repère {i + 1}" for i in range(n)]}), []
        if "translate the spoken lines" in system:
            req = json.loads(user)
            return json.dumps({lang: {"hook_title": f"[{lang}] hook",
                                      "scenes": [{"text": f"[{lang}] " + sc["text"], "on_screen": ""} for sc in req["scenes"]]}
                               for lang in req["target_languages"]}), []
        if "posting copy" in system:
            return json.dumps({"tiktok": {"caption": "c", "hashtags": ["#a"], "pinned_comment": "p"},
                               "instagram": {"caption": "c", "hashtags": ["#a"], "alt_text": "alt"},
                               "youtube": {"title": "t", "description": "d #Shorts", "tags": ["t"]},
                               "cover_text": {"fr": "x", "ary": "y"}}), []
        if "growth analyst" in system:
            return json.dumps({"summary": "s", "double_down": ["d"], "stop_or_fix": [], "hook_insights": [],
                               "length_insight": "", "posting_time_insight": "", "next_experiments": [], "confidence": "low"}), []
        raise AssertionError("unexpected prompt: " + system[:80])


def S(role, vis, text, on="", b=""):
    return {"role": role, "visual": vis, "text": text, "on_screen": on, "broll_prompt": b}


SCRIPT = {
    "title": "Test safran", "series": "test_du_chef", "language": "ary",
    "hook_title": {"fr": "SAFRAN FAUX ?", "ary": "زعفران مزور؟"},
    "scenes": [
        S("hook", "avatar", "واش الزعفران اللي شريتي مزور؟ جرب هادشي."),
        S("step", "broll", "حط جوج شعيرات فكاس د الما بارد.", "الما بارد", "Two saffron threads dropping into a glass of cold water, macro, natural light"),
        S("step", "broll", "شوف اللون: إيلا تطلق بسرعة بزاف، شك فيه.", "", "Water slowly turning golden around saffron threads, macro, timelapse"),
        S("result", "broll", "الزعفران الحقيقي كيطلق اللون بشوية.", "", "Close-up of golden saffron color diffusing in a clear glass"),
        S("limit", "avatar", "هادا غير مؤشر، ماشي تحليل د المختبر.", "مؤشر"),
        S("step", "broll", "الأهم: شوف الأصل والثمن والعلامة الرسمية.", "", "Hands holding a labelled saffron jar in a Moroccan souk, no readable text"),
        S("cta", "avatar", "وانتا، جربتي هاد التيست؟ كتب ليا فالكومونتير."),
    ],
    "claims": [{"claim": "cold water test is an indicator", "kind": "test", "confidence": "high"}],
    "needs_expert_review": False, "search_keywords": ["safran"],
}


class FakeResp:
    def __init__(self, status=200, js=None, content=b"", text=""):
        self.status_code, self._js, self.content, self.text = status, js, content, text or json.dumps(js or {})

    def json(self):
        return self._js
