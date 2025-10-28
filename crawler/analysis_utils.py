import re
import dateparser
import spacy

# ---- spaCy 로드 (모델은 Dockerfile에서 이미 설치됨) ----
nlp = spacy.load("en_core_web_sm")

# ---- 국가/조직/산업/공격 목적 등 규칙 정의 ----
COUNTRY_MAP = {
    r"\b(usa|u\.?s\.?|united states|america|us-based|north america)\b": "United States",
    r"\b(korea|south[\s\-]?korea|republic of korea)\b": "South Korea",
    r"\b(japan|jp|tokyo)\b": "Japan",
    r"\b(china|prc|cn|mainland china)\b": "China",
    r"\b(russia|ru|moscow)\b": "Russia",
    r"\b(france|fr|paris)\b": "France",
    r"\b(india|in|new delhi|mumbai)\b": "India",
    r"\b(germany|de|berlin)\b": "Germany",
    r"\b(italy|it|rome)\b": "Italy",
    r"\b(spain|es|madrid)\b": "Spain",
    r"\b(united kingdom|uk|england|britain|london|gb)\b": "United Kingdom",
    r"\b(uae|united arab emirates|dubai|abu dhabi)\b": "UAE",
}

THREAT_GROUPS = [
    "lockbit", "blackcat", "revil", "cl0p", "lazarus",
    "royal", "conti", "blackbasta", "ragnar", "play", "darkside",
]

VICTIM_SCOPE_LABELS = {
    "personal data exposure": [r"\b(user|account|email|password|credential|citizen|profile)\b"],
    "corporate data exposure": [r"\b(company|employee|customer|business|vendor|partner|corporate)\b"],
    "government data exposure": [r"\b(government|ministry|police|passport|citizen|gov|department)\b"],
    "financial data exposure": [r"\b(financial|bank|card|credit|iban|wallet|btc|bitcoin|payment)\b"],
}

ATTACK_PURPOSE_LABELS = {
    "ransomware attack": [r"\b(ransomware|encrypt|decrypt|lockbit|blackcat|ransom)\b"],
    "data breach": [r"\b(breach|leak|dump|database|sql|compromised|exfiltration)\b"],
    "credential leak": [r"\b(credential|combo|password|login|hash)\b"],
    "sale of data": [r"\b(sell|price|market|vendor|trade|auction)\b"],
    "financial fraud": [r"\b(fraud|scam|carding|phishing|spoof)\b"],
    "hacktivism": [r"\b(hacktivis|operation|op)\b"],
}

INDUSTRY_LABELS = {
    "telecommunications": [r"\b(telecom|carrier|fiber|mobile|isp)\b"],
    "finance": [r"\b(bank|credit|card|loan|finance|payment|atm|wallet)\b"],
    "healthcare": [r"\b(hospital|clinic|medical|health|pharma|lab)\b"],
    "education": [r"\b(school|university|college|student|academy)\b"],
    "government": [r"\b(gov|ministry|police|passport|citizen|municipal|public sector)\b"],
    "retail/e-commerce": [r"\b(shop|market|retail|store|commerce|e-?commerce)\b"],
    "energy": [r"\b(energy|oil|gas|power|electricity|utility)\b"],
    "transportation/logistics": [r"\b(transport|freight|shipping|logistics|ltl|trucking|carrier|delivery)\b"],
}

EMAIL_RE = re.compile(r"\b[\w\.-]+@[\w\.-]+\.\w{2,}\b", re.I)
PHONE_RE = re.compile(r"\+?\d[\d\-\s]{6,}\d")
DATE_CANDIDATE = re.compile(r"\b(20\d{2}|19\d{2})([-./\s]?(0?[1-9]|1[0-2]))?([-./\s]?(0?[1-9]|[12]\d|3[01]))?\b")

# ---- 내부 유틸 함수 ----
def _first_match(text, patterns):
    return any(re.search(p, text, flags=re.I) for p in patterns)

def _label_by_rules(text, rules, default="미확인"):
    for label, pats in rules.items():
        if _first_match(text, pats):
            return label
    return default

def _countries(text):
    found = []
    low = text.lower()
    for pat, cname in COUNTRY_MAP.items():
        if re.search(pat, low, flags=re.I) and cname not in found:
            found.append(cname)
    return found

def _threat_group(text):
    low = text.lower()
    for g in THREAT_GROUPS:
        if re.search(rf"\b{re.escape(g)}\b", low):
            return g.upper()
    return "미확인"

def _organization_candidates(text):
    toks = re.findall(r"[A-Z][A-Za-z0-9&\-/]{2,}(?:\s+[A-Z][A-Za-z0-9&\-/]{2,}){0,3}", text)
    bad = {"NAME","MAIL","PHONE","ADDRESS","CITY","SEX","DATE","SERVER","CSV","JSON","SQL","HIDDEN","CONTENT"}
    out = []
    for t in toks:
        if any(x.upper() in bad for x in re.split(r"[\s/,&-]+", t)):
            continue
        if 3 <= len(t) <= 80 and t not in out:
            out.append(t)
    return out[:5]

def _attack_date(text):
    m = DATE_CANDIDATE.search(text)
    if not m:
        return None
    dt = dateparser.parse(m.group(0), settings={"PREFER_DATES_FROM": "past"})
    if dt and 1970 <= dt.year <= 2035:
        return dt.strftime("%Y-%m-%d")
    return None

# ---- 핵심 함수 ----
def analyze_quick(content: str, title: str | None = None) -> dict:
    text = f"{title or ''}\n{content or ''}"
    text = re.sub(r"\s+", " ", text).strip()

    # 규칙 기반 탐지
    countries = _countries(text)
    group = _threat_group(text)
    scope = _label_by_rules(text, VICTIM_SCOPE_LABELS)
    purpose = _label_by_rules(text, ATTACK_PURPOSE_LABELS)
    industry = _label_by_rules(text, INDUSTRY_LABELS)
    orgs = _organization_candidates(text)
    attack_date = _attack_date(text)

    # spaCy NER 기반 보강
    doc = nlp(text)
    for ent in doc.ents:
        if ent.label_ == "GPE" and ent.text not in countries:
            countries.append(ent.text)
        elif ent.label_ == "ORG" and ent.text not in orgs:
            orgs.append(ent.text)

    # PII 탐지
    pii = {
        "emails": len(EMAIL_RE.findall(text)),
        "phones": len(PHONE_RE.findall(text)),
    }

    # 신뢰도 계산 (가중치 기반)
    conf = 0.3
    if countries: conf += 0.15
    if group != "미확인": conf += 0.1
    if scope != "미확인": conf += 0.15
    if purpose != "미확인": conf += 0.15
    if industry != "미확인": conf += 0.1
    if orgs: conf += 0.1
    conf = min(0.98, round(conf, 2))

    return {
        "attack_date": attack_date,
        "country": countries or ["미확인"],
        "organization": orgs or [],
        "threat_group": group,
        "victim_scope": scope,
        "attack_purpose": purpose,
        "industry": industry,
        "pii_indicators": pii,
        "confidence": conf,
    }
