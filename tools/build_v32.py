# -*- coding: utf-8 -*-
"""v3.2 static site builder.

Reads the three content repos, assigns records to century sites, renders
11 sites in Chinese and English, and writes workspace/release/<site>/.
"""
import json
import os
import random
import re
import shutil
import sys
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sitekit as K  # noqa: E402
import home_daily as HD  # noqa: E402

ROOT = K.ROOT
RELEASE = ROOT / "workspace" / "release"
DATA = ROOT / "workspace" / "data"
PAINT = ROOT / "repos" / "painting-history-and-craft"
PHOTO = ROOT / "repos" / "photography-history-and-craft"
AI = ROOT / "repos" / "ai-image-generation-guide"
CORE = ROOT / "repos" / "core"

RECORD_SITES = ("pre19century", "19century", "20century", "21century", "aiera")
CONTENT_SITES = ("main", "paint", "painting", "photo", "photography", "ai")
SITE_TITLES = {
    "paint": ("绘画史", "Painting History"),
    "painting": ("学画画", "Learn to Paint"),
    "photo": ("摄影史", "Photography History"),
    "photography": ("学拍照", "Learn Photography"),
    "ai": ("AI 画图", "AI Images"),
}
TYPE_LABELS = {
    "chapters": ("章节", "Chapters"),
    "movements": ("流派", "Movements"),
    "artists": ("艺术家", "Artists"),
    "periods": ("时期", "Periods"),
    "regions": ("地域", "Regions"),
    "trails": ("路线", "Trails"),
    "techniques": ("技法", "Techniques"),
    "readings": ("阅读", "Readings"),
    "dialogues": ("对话", "Dialogues"),
    "eras": ("时代", "Eras"),
    "photographers": ("摄影家", "Photographers"),
    "exhibitions": ("展览", "Exhibitions"),
    "themes": ("主题", "Themes"),
    "processes": ("工艺", "Processes"),
    "glossary": ("术语", "Glossary"),
    "exercises": ("练习", "Exercises"),
    "materials": ("材料", "Materials"),
    "conservation": ("修复", "Conservation"),
    "looking": ("观看", "Looking"),
    "gear": ("器材", "Gear"),
    "exposure": ("曝光", "Exposure"),
    "printing": ("印放", "Printing"),
    "color": ("色彩", "Colour"),
    "digital": ("数字", "Digital"),
    "workflow": ("流程", "Workflow"),
}


def load_images():
    for rel in ("workspace/data/preview-images.json", "workspace/preview-images.json"):
        path = ROOT / rel
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
    return {}


IMAGES = load_images()


CREATOR_UNKNOWN = "作者不详（源站未著录）"

CREATOR_MAP = {
    "john oxley library": "State Library of Queensland",
    "société industrielle de photographie": "Société Industrielle de Photographie",
    "agence de presse meurisse": "Agence de presse Meurisse",
    "white house": "White House Photographic Office",
    "reagan": "White House Photographic Office",
    "library of congress": "Library of Congress",
    "national archives": "U.S. National Archives",
    "nasa": "NASA",
    "u.s. navy": "U.S. Navy",
    "us navy": "U.S. Navy",
    "u.s. air force": "U.S. Air Force",
    "u.s. army": "U.S. Army",
    "metropolitan transportation authority": "MTA New York",
    "national weather service": "National Weather Service",
    "bureau of reclamation": "Bureau of Reclamation",
    "ministry of information": "Ministry of Information Photo Division",
    "war office": "War Office, UK",
    "department of state": "U.S. Department of State",
    "united states. army. signal corps": "U.S. Army Signal Corps",
    "combined joint task force": "Combined Joint Task Force",
    "event horizon telescope": "Event Horizon Telescope",
    "20th century fox": "20th Century Fox",
    "columbia pictures": "Columbia Pictures",
    "directed by stanley kubrick": "Stanley Kubrick / Columbia Pictures",
    "artificial intelligence": "AI-generated image",
    "official u.s. navy page": "U.S. Navy",
    "korea.net": "Korea.net",
    "ministère du commerce": "Government of France",
    "ministere du commerce": "Government of France",
    "gobierno de la ciudad": "Government of Buenos Aires",
    "featherweight.wx": "NOAA / National Weather Service",
    "nws forecast": "National Weather Service",
    "danilo borges": "Danilo Borges",
    "master sgt. mark c. olsen": "Mark C. Olsen / U.S. Air Force",
    "u.s. coast guard": "U.S. Coast Guard",
    "post of the soviet union": "Soviet Union Post",
    "official press photographer": "Tunisian Ministry of Information",
    "bethesda, md": "U.S. National Library of Medicine",
    "website layout: valve": "Valve Corporation / Maddy Makes Games",
    "image iss": "NASA",
    "astronaut photograph": "NASA",
    "marco polo": "Marco Polo / Christopher Columbus",
    "hiram bingham": "Hiram Bingham III",
    "photographer-otto": "Otto C. Perry",
    "chief photographer's mate": "Robert F. Sargent / U.S. Coast Guard",
}


def clean_creator(value):
    """Keep the public credit line short and human-readable.

    Source pages often paste a whole caption, licence notice or uploader
    history into the creator field. The page should show a name, not that
    block; if no reliable name survives, say so explicitly.
    """
    s = str(value or "").replace("\r", "").strip()
    if not s:
        return ""
    low = s.lower()
    if any(x in low for x in (
        "unknown", "unclear", "anonymous", "no machine-readable",
        "item is held", "this file", "book edited", "miscellaneous items",
        "series:", "from an album", "title insurance", "african american photographs",
        "please complete author", "related names", "path data",
    )):
        return CREATOR_UNKNOWN
    for key, name in CREATOR_MAP.items():
        if key in low:
            return name
    s = re.sub(r"^(?:attribué à|attribue a|by|photo by)\s+", "", s, flags=re.I)
    s = re.split(
        r"\s*(?:[.;]\s*)?(?:photographe|photographer|fonction|auteur|"
        r"photo dept|official photographer|staff photographer)\b",
        s, flags=re.I,
    )[0]
    s = re.split(r"\s*[;|]\s*", s)[0]
    s = re.sub(r"\s*\([^)]*\)\s*", " ", s)
    s = s.strip(" .,-")
    s = re.sub(r"\s+", " ", s)
    if len(s) > 48:
        return CREATOR_UNKNOWN
    return s or CREATOR_UNKNOWN


def clean_body_text(body):
    """Remove pasted uploader/licence blocks from auto-generated record notes."""
    text = str(body or "")
    text = text.replace("***", "·").replace("。。", "。").replace("，，", "，").replace("；；", "；").replace("、、", "、")
    if ".mw-parser-output" in text:
        text = re.sub(r"\.mw-parser-output[^{}]*\{[^{}]*\}", " ", text)
        text = re.sub(r"(?:body|html)\.[^{}]*\{[^{}]*\}", " ", text)
        text = re.sub(r"\{[^{}]*\}", " ", text)
        text = re.sub(r"@media[^{]*\{?", " ", text)
        text = re.sub(r"body\.skin--responsive\s*", " ", text)
        text = re.sub(r"\s+", " ", text).strip()
    markers = ("Unknown author", "derivative work", "Photographe", "Fonction ind",
               "Flickr:", "http://", "https://", ".jpg", "www.")
    # Word-boundary match: substring hits false-positive on ordinary English words
    # containing a noise fragment (e.g. "Photographers" contains "Photographe").
    if not any(re.search(re.escape(m) + r"\b", text) for m in markers):
        return text
    if "；来源：" in text:
        head, rest = text.split("；来源：", 1)
        first = head.split("。", 1)[0].strip()
        if first:
            return first.rstrip("。；， ") + "。来源：" + rest
    text = re.sub(r"[^.]*?(?:Flickr:|Photographe\b|photographe\b|derivative work\b|Unknown author\b|Fonction ind\b)[^.]*?\.\s*", "", text)
    return re.sub(r"\s{2,}", " ", text).strip()


def clean_caption(caption):
    """Drop a pasted credit block from a figure caption, keep the title/date."""
    text = str(caption or "").strip().replace("***", "·")
    markers = ("Unknown author", "derivative work", "Photographe", "Fonction ind",
               "Flickr:", "http://", "https://", ".jpg", "www.")
    if not any(m in text for m in markers):
        return text
    for mark in ("《", "“"):
        if mark in text:
            return text[text.index(mark):].lstrip("《“ ")
    m = re.search(r"(?<!\d)(1[5-9]\d{2}|20\d{2})(?!\d)", text)
    if m:
        return text[m.start():].lstrip(" ,，")
    return ""


def load_records():
    records = []
    for repo, sub, coll in (
        (PAINT, "paintings", "paintings"),
        (PHOTO, "photos", "photos"),
        (PHOTO, "objects", "objects"),
        (PHOTO, "links", "links"),
        (PHOTO, "stories", "stories"),
    ):
        base = repo / sub
        if not base.exists():
            continue
        for p in base.rglob("*.md"):
            if p.name in ("README.md",):
                continue
            meta, body = K.read_md(p)
            if not meta.get("id"):
                continue
            meta["creator"] = clean_creator(meta.get("creator"))
            meta["creator_en"] = clean_creator(meta.get("creator_en") or meta.get("creator"))
            records.append({"meta": meta, "body": clean_body_text(body.strip()), "collection": coll, "path": p})
    return records


def year_of(meta):
    """Single implementation shared with the homepage links (sitekit)."""
    return K.year_of(meta)


def century_of(meta):
    return K.century_of(meta)


def record_kind(collection):
    return {"paintings": "painting", "photos": "photo", "objects": "object", "links": "links", "stories": "story"}[collection]


def record_path(rec):
    kind = record_kind(rec["collection"])
    if kind == "links":
        return "/links/%s.html" % rec["meta"]["id"]
    return "/%s/%s.html" % (kind, rec["meta"]["id"])


def image_url(rec, century=None):
    meta = rec["meta"]
    if str(meta.get("image_suppressed") or "").lower() in ("1", "true", "yes"):
        return "", ""
    if str(meta.get("commercial_ok") or "").lower() not in ("1", "true", "yes"):
        return "", ""
    rid = meta["id"]
    hit = IMAGES.get(rid)
    if hit:
        cent = hit.get("century") or century
        target = hit["target"].replace("\\", "/")
        marker = "/images/%s/" % cent
        if marker in target:
            rel = target.split(marker, 1)[1]
            return "https://%s.chenhua.net/%s" % (cent, rel), "https://%s.chenhua.net/thumbs/%s" % (cent, rel)
    src = str(rec["meta"].get("image") or "").strip()
    if src.startswith("/") or (src.startswith("https://") and "chenhua.net/" in src):
        return src, ""
    return "", ""


def clean_title(text, limit=120):
    text = str(text or "").replace("\r", "").strip()
    text = text.split("\n", 1)[0].strip()
    text = re.split(r"\.mw-parser-output", text, flags=re.I)[0].strip()
    text = re.sub(r"\s+", " ", text).replace("***", "·")
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


# English catalogue values. Most painting records already carry *_en fields;
# these maps cover the photo/object records and the remaining common labels.
EN_RECORDS = {}
EN_CREATOR = {
    "作者不详（源站未著录）": "Unknown (not recorded by source)",
    "作者见 Wikimedia Commons": "Creator listed on Wikimedia Commons",
    "佚名": "Anonymous",
    "大東京写真帖": "Dai Tokyo Shashin-cho",
    "Toho Company Ltd. (東宝株式会社)": "Toho Company Ltd.",
    "望月小太郎": "Mochizuki Kotaro",
    "瑞丽江的河水": "Ruili River",
    "Mainly based on 徐光啟's 《崇禎曆書》 (late Ming Dynasty)": "Mainly based on Xu Guangqi's Chongzhen Lishu (late Ming)",
    "Mainly based on 徐光啟's 《崇禎曆書》": "Mainly based on Xu Guangqi's Chongzhen Lishu",
    "富山県内務部第四課": "Toyama Prefecture, Interior Department, Fourth Section",
    "小川一真": "Ogawa Kazumasa",
    "投稿者がスキャン": "Uploader's scan",
    "毎日新聞社「日本の肖像」・「毎日グラフ」1950年6月10日号": "Mainichi Shimbun, Nihon no Shozo / Mainichi Graph, 10 June 1950",
    "文藝春秋": "Bungeishunju",
    "首相官邸ホームページ": "Prime Minister's Office website",
    "Taak（原上传者）": "Taak (original uploader)",
    "Flickr 用户": "Flickr user",
    "Flickr 用户 libertinus": "Flickr user libertinus",
    "Flickr 用户 wolfgangstaudt": "Flickr user wolfgangstaudt",
    "冰岛大学地球科学研究所；衍生处理：Rémih": "Institute of Earth Sciences, University of Iceland; derivative processing: Rémih",
    "양동욱（Yang Dong-wook，韩国国防宣传媒体处官方摄影师）": "Yang Dong-wook (official photographer, Defence Media Agency, Republic of Korea)",
    "金琛玮": "Jin Chenwei",
    "厄瓜多尔总统府": "Presidential Palace of Ecuador",
    "沈周": "Shen Zhou",
    "華喦": "Hua Yan",
    "丰斯·海恩斯布鲁克": "Fons Heijnsbroek",
    "扬·凡·艾克": "Jan van Eyck",
    "老彼得·勃鲁盖尔": "Pieter Bruegel the Elder",
    "伦勃朗": "Rembrandt",
    "居斯塔夫·库尔贝": "Gustave Courbet",
    "克劳德·莫奈": "Claude Monet",
    "保罗·塞尚": "Paul Cézanne",
    "馬遠": "Ma Yuan",
    "雅克-路易·大卫": "Jacques-Louis David",
    "约瑟夫·马洛德·威廉·透纳": "J. M. W. Turner",
    "文森特·梵高": "Vincent van Gogh",
    "恩斯特·路德维希·基尔希纳": "Ernst Ludwig Kirchner",
    "瓦西里·康定斯基": "Wassily Kandinsky",
    "皮特·蒙德里安": "Piet Mondrian",
    "顾恺之（传）": "Gu Kaizhi (attributed)",
    "列奥纳多·达·芬奇": "Leonardo da Vinci",
    "歌川广重": "Utagawa Hiroshige",
    "葛饰北斋": "Katsushika Hokusai",
    "爱德华·马奈": "Édouard Manet",
    "爱德华·蒙克": "Edvard Munch",
    "范宽（传）": "Fan Kuan (attributed)",
    "范宽": "Fan Kuan",
    "王蒙": "Wang Meng",
    "黄公望": "Huang Gongwang",
    "倪瓒": "Ni Zan",
    "桑德罗·波提切利": "Sandro Botticelli",
    "阿尔布雷希特·丢勒": "Albrecht Dürer",
    "卡拉瓦乔": "Caravaggio",
    "埃尔·格列柯": "El Greco",
    "迭戈·委拉斯开兹": "Diego Velázquez",
    "约翰内斯·维米尔": "Johannes Vermeer",
    "弗朗西斯科·戈雅": "Francisco Goya",
    "让-奥古斯特-多米尼克·安格尔": "Jean-Auguste-Dominique Ingres",
    "让-弗朗索瓦·米勒": "Jean-François Millet",
    "詹姆斯·麦克尼尔·惠斯勒": "James McNeill Whistler",
    "保罗·高更": "Paul Gauguin",
    "卡米耶·毕沙罗": "Camille Pissarro",
    "保罗·克利": "Paul Klee",
    "巨然": "Juran",
    "李公麟": "Li Gonglin",
    "张择端": "Zhang Zeduan",
    "王希孟": "Wang Ximeng",
    "李迪": "Li Di",
    "李嵩": "Li Song",
    "梁楷": "Liang Kai",
    "牧溪（法常）": "Muqi (Fachang)",
    "趙孟頫": "Zhao Mengfu",
    "王冕": "Wang Mian",
    "倪瓚": "Ni Zan",
    "趙雍": "Zhao Yong",
    "錢選": "Qian Xuan",
    "乔托": "Giotto",
    "马萨乔": "Masaccio",
    "保罗·乌切洛": "Paolo Uccello",
    "罗希尔·凡·德·魏登": "Rogier van der Weyden",
    "弗拉·安杰利科": "Fra Angelico",
    "安德烈亚·曼特尼亚": "Andrea Mantegna",
    "希罗尼穆斯·博斯": "Hieronymus Bosch",
    "乔尔乔内": "Giorgione",
    "米开朗基罗": "Michelangelo",
    "拉斐尔": "Raphael",
    "提香": "Titian",
    "提香（及工作室）": "Titian (and workshop)",
    "彼得·保罗·鲁本斯": "Peter Paul Rubens",
    "阿尔泰米西娅·真蒂莱斯基": "Artemisia Gentileschi",
    "尼古拉·普桑": "Nicolas Poussin",
    "石涛": "Shitao",
    "郎世宁": "Giuseppe Castiglione",
    "弗朗索瓦·布歇": "François Boucher",
    "卡斯帕·大卫·弗里德里希": "Caspar David Friedrich",
    "约翰·康斯太勃尔": "John Constable",
    "欧仁·德拉克罗瓦": "Eugène Delacroix",
    "伊凡·艾瓦佐夫斯基": "Ivan Aivazovsky",
    "奥诺雷·杜米埃": "Honoré Daumier",
    "居斯塔夫·卡耶博特": "Gustave Caillebotte",
    "埃德加·德加": "Edgar Degas",
    "贝尔特·莫里索": "Berthe Morisot",
    "皮埃尔-奥古斯特·雷诺阿": "Pierre-Auguste Renoir",
    "伊利亚·列宾": "Ilya Repin",
    "约翰·辛格·萨金特": "John Singer Sargent",
    "乔治·修拉": "Georges Seurat",
    "居斯塔夫·莫罗": "Gustave Moreau",
    "亨利·德·图卢兹-洛特雷克": "Henri de Toulouse-Lautrec",
    "古斯塔夫·克里姆特": "Gustav Klimt",
    "亨利·马蒂斯": "Henri Matisse",
    "奥迪隆·雷东": "Odilon Redon",
    "费尔南·莱热": "Fernand Léger",
    "卡济米尔·马列维奇": "Kazimir Malevich",
    "阿梅代奥·莫迪利亚尼": "Amedeo Modigliani",
    "弗朗西斯·皮卡比亚": "Francis Picabia",
    "库尔特·施维特斯": "Kurt Schwitters",
    "查尔斯·希勒": "Charles Sheeler",
    "格兰特·伍德": "Grant Wood",
    "徐悲鸿": "Xu Beihong",
    "马克斯·贝克曼": "Max Beckmann",
    "阿希尔·戈尔基": "Arshile Gorky",
    "帕米贾尼诺": "Parmigianino",
    "让-巴蒂斯特-西梅翁·夏尔丹": "Jean-Baptiste-Siméon Chardin",
    "让-奥诺雷·弗拉戈纳尔": "Jean-Honoré Fragonard",
    "埃贡·席勒": "Egon Schiele",
    "杜乔·迪·博宁塞尼亚": "Duccio di Buoninsegna",
    "阿尼奥洛·布龙齐诺": "Agnolo Bronzino",
    "徐渭": "Xu Wei",
    "让-安托万·华托": "Jean-Antoine Watteau",
    "喜多川歌麿": "Kitagawa Utamaro",
    "约瑟夫·马洛德·威廉·特纳": "J. M. W. Turner",
    "阿诺德·勃克林": "Arnold Böcklin",
    "罗贝尔·德劳内": "Robert Delaunay",
    "胡安·格里斯": "Juan Gris",
}

EN_MEDIUM = {
    "摄影": "photograph",
    "纪实照片": "documentary photograph",
    "航天影像": "space image",
    "蛋白印相": "albumen print",
    "明信片": "postcard",
    "彩色印刷": "colour print",
    "彩色照片": "colour photograph",
    "银版": "daguerreotype",
    "盐纸": "salted paper print",
    "官方档案": "official archive",
    "纸品实物": "paper object",
    "印刷品": "printed matter",
    "立体照片": "stereograph",
    "器物": "object",
    "文书": "document",
    "版画": "print",
    "彩色石版画": "colour lithograph",
    "锡版": "tintype",
    "玻璃底片": "glass negative",
    "海报": "poster",
    "石版画": "lithograph",
    "木刻插图": "woodcut illustration",
    "油画": "oil painting",
    "蛋彩": "tempera",
    "纸本设色": "ink and colour on paper",
    "绢本设色": "ink and colour on silk",
    "油画（布面）": "oil on canvas",
    "木板油画": "oil on panel",
    "纸本水墨": "ink on paper",
    "绢本水墨": "ink on silk",
    "铜版": "copper plate",
    "细密画": "miniature",
    "绘画": "painting",
    "手抄本": "manuscript",
    "湿壁画": "fresco",
    "油画（木板）": "oil on panel",
    "铜版画": "copperplate print",
    "素描": "drawing",
    "版画（彩色木刻）": "colour woodcut",
    "木刻": "woodcut",
    "布面油画": "oil on canvas",
    "布面丙烯": "acrylic on canvas",
    "壁画": "mural",
    "木版画": "woodblock print",
    "水彩": "watercolour",
    "纸本水粉": "gouache on paper",
    "蛋彩（木板）": "tempera on panel",
    "油画（木板，后转布）": "oil on panel, transferred to canvas",
    "蛋彩（布面）": "tempera on canvas",
    "金箔": "gold leaf",
    "油画（布）": "oil on canvas",
    "油画（壁画转布面）": "oil on canvas, transferred from mural",
    "油画（亚麻布）": "oil on linen",
    "蚀刻版画": "etching",
    "版画（手工上色木刻）": "hand-coloured woodcut",
    "蛋彩与粉彩": "tempera and pastel",
    "蛋彩与油彩（纸板）": "tempera and oil on board",
    "油画（布面，金箔）": "oil and gold leaf on canvas",
    "素描（石墨、毛笔、墨）": "drawing, graphite, brush and ink",
    "石版画海报": "lithograph poster",
    "素描（水粉、水彩、石墨）": "drawing, gouache, watercolour and graphite",
    "彩色石版画": "colour lithograph",
    "水彩与墨（纸）": "watercolour and ink on paper",
    "拼贴": "collage",
    "油画（纤维板）": "oil on fibreboard",
    "水彩、石墨、钢笔与墨水": "watercolour, graphite, pen and ink",
    "绘画（媒材未载）": "painting (medium not recorded)",
    "器物": "object",
    "文书": "document",
}

EN_REGION = {
    "世界": "World",
    "跨地域": "Cross-regional",
    "北美": "North America",
    "欧洲": "Europe",
    "太空": "Space",
    "南亚": "South Asia",
    "西亚·北非": "West Asia and North Africa",
    "中南美": "Latin America",
    "中国": "China",
    "中国台湾": "Taiwan, China",
    "东南亚": "Southeast Asia",
    "大洋洲": "Oceania",
    "东亚": "East Asia",
    "极地": "Polar regions",
    "撒哈拉以南非洲": "Sub-Saharan Africa",
    "中亚": "Central Asia",
    "亚洲": "Asia",
    "美洲": "Americas",
}

EN_SOURCE = {
    "维基共享资源": "Wikimedia Commons",
    "克利夫兰艺术博物馆": "Cleveland Museum of Art",
    "史密森尼 非裔美国人历史文化馆": "Smithsonian National Museum of African American History and Culture",
    "史密森尼 美国艺术博物馆": "Smithsonian American Art Museum",
    "史密森尼 国家邮政博物馆": "Smithsonian National Postal Museum",
    "史密森尼 美国国家历史博物馆": "Smithsonian National Museum of American History",
    "切斯特·比蒂图书馆": "Chester Beatty Library",
    "大都会艺术博物馆": "The Metropolitan Museum of Art",
    "荷兰国立博物馆": "Rijksmuseum",
    "惠康收藏": "Wellcome Collection",
    "阿尔贝蒂娜博物馆": "Albertina",
    "罗马尼亚遗产研究院": "Romanian Institute of National Heritage",
    "芝加哥艺术博物馆": "Art Institute of Chicago",
    "纽约现代艺术博物馆": "Museum of Modern Art, New York",
    "蓬皮杜中心": "Centre Pompidou",
    "Wikimedia Commons / 艺术家自发布": "Wikimedia Commons / artist release",
}

EN_LICENSE = {
    "No known copyright restrictions（来源声明，非许可）": "No known copyright restrictions (source statement, not a licence)",
    "Public Domain (美国政府作品)": "Public domain (U.S. Government work)",
}

# rights_status is a site-internal enum, not a licence name; translate the enum.
EN_RIGHTS = {
    "公有领域": "Public domain",
    "PD": "Public domain",
    "CC0": "CC0",
    "CC 授权": "Creative Commons licence",
    "CC-BY-SA": "CC BY-SA",
    "NKCR": "No known copyright restrictions (source statement, not a licence)",
}

EN_MOVEMENT = {
    "文艺复兴版画": "Renaissance printmaking",
    "印象主义": "Impressionism",
    "现实主义": "Realism",
    "后印象主义": "Post-Impressionism",
    "新艺术": "Art Nouveau",
    "象征主义": "Symbolism",
    "表现主义": "Expressionism",
    "立体主义": "Cubism",
    "未来主义": "Futurism",
    "抽象艺术": "Abstract art",
    "超现实主义": "Surrealism",
    "巴洛克": "Baroque",
    "洛可可": "Rococo",
    "新古典主义": "Neoclassicism",
    "浪漫主义": "Romanticism",
    "写实主义": "Realism",
    "学院派": "Academic art",
    "北方文艺复兴": "Northern Renaissance",
    "威尼斯画派": "Venetian school",
    "佛罗伦萨画派": "Florentine school",
    "北宋山水": "Northern Song landscape",
    "南宋山水": "Southern Song landscape",
    "文人画": "Literati painting",
    "院体画": "Court painting",
    "浮世绘": "Ukiyo-e",
    "日本画": "Nihonga",
    "现代主义": "Modernism",
    "抽象表现主义": "Abstract Expressionism",
    "波普艺术": "Pop art",
    "极简主义": "Minimalism",
    "观念艺术": "Conceptual art",
    "唯美主义": "Aestheticism",
    "精确主义": "Precisionism",
}

EN_HOLDING = {
    "未著录": "Not recorded",
    "艺术家自发布（非博物馆馆藏）": "Artist release (not a museum collection)",
    "多馆藏（版画多版）": "Multiple collections (print editions)",
    "维基共享资源（原件藏地未著录）": "Wikimedia Commons (original holding not recorded)",
}


def meta_en(meta, key):
    """Return one catalogue field in English, preferring an explicit *_en value.

    Two data-layer quirks force the fallback:
    - clean_creator() normalises unknown/long credits to CREATOR_UNKNOWN (Chinese)
      and load_records() copies that into creator_en;
    - many painting records carry a Chinese value in movement_en / dimensions_en.
    So whenever the explicit *_en value is itself a known Chinese label (or still
    contains CJK while a mapping exists), fall through to the mapping instead of
    handing Chinese back to an English page.
    """
    explicit = meta.get(key + "_en")
    if explicit not in (None, ""):
        mapped = _EN_FALLBACK.get(key)
        if mapped is not None and str(explicit) in mapped:
            return mapped[str(explicit)]
        if mapped is None and key == "dimensions" and re.search(r"[\u4e00-\u9fff]", str(explicit)):
            return _en_dimensions(str(explicit))
        return explicit
    value = meta.get(key)
    if value in (None, ""):
        return ""
    mapped = _EN_FALLBACK.get(key)
    if mapped is not None:
        return mapped.get(str(value), value)
    if key == "dimensions":
        return _en_dimensions(str(value))
    return value


# key -> mapping used by meta_en when the explicit *_en value is still Chinese.
_EN_FALLBACK = {
    "creator": EN_CREATOR,
    "medium": EN_MEDIUM,
    "region": EN_REGION,
    "source_short": EN_SOURCE,
    "license": EN_LICENSE,
    "rights_status": EN_RIGHTS,
    "holding": EN_HOLDING,
    "movement": EN_MOVEMENT,
}


def _en_dimensions(text):
    text = str(text).replace("厘米", "cm").replace("公分", "cm")
    text = text.replace("尺寸依馆藏著录", "Dimensions not recorded")
    text = text.replace("未著录", "Not recorded")
    text = text.replace("（图像）", " (image)").replace("（纸张）", " (sheet)")
    return text


def record_title(meta, lang):
    if lang == "en":
        tr = EN_RECORDS.get(meta.get("id"), {})
        title = clean_title(tr.get("title") or meta.get("title_en") or meta.get("title") or meta.get("id", ""))
        suffix = "related historical image"
    else:
        title = clean_title(K.pick(meta, "title", "zh", meta.get("id", "")))
        suffix = "相关历史影像"
    if str(meta.get("id", "")).startswith("today-"):
        m = re.search(r"\s*[·•]\s*(?:影像|Image)\s*\d+\s*$", title, re.I)
        if m:
            topic = title[:m.start()].strip(" ·•")
            return f"{topic}：{suffix}" if lang != "en" else f"{topic}: {suffix}"
    return title


def record_note(meta, lang):
    if lang == "en":
        tr = EN_RECORDS.get(meta.get("id"), {})
        note = tr.get("note") or meta.get("note_en") or meta.get("description_en") or ""
        noise = ("Unknown author", "derivative work", "Photographe", "Fonction ind",
                 "Flickr:", "http://", "https://", ".jpg", "www.")
        # Word-boundary match: plain substring hits false-positive on ordinary English
        # words that merely contain a noise fragment (e.g. "Photographers" contains
        # "Photographe"). Require the fragment to end at a word boundary.
        if any(re.search(re.escape(m) + r"\b", note) for m in noise):
            bits = []
            title = clean_title(meta.get("title_en") or meta.get("title") or "")
            year = year_of(meta)
            if title:
                bits.append("%s%s." % (title, (", %s" % year) if year else ""))
            for label, value in (("Medium", meta_en(meta, "medium")),
                                 ("Source", meta_en(meta, "source_short")),
                                 ("Licence", meta_en(meta, "license"))):
                if value:
                    bits.append("%s: %s." % (label, value))
            return " ".join(bits)
        return clean_body_text(note)
    return ""


def card_html(rec, lang, site_key):
    meta = rec["meta"]
    title = record_title(meta, lang)
    year = (str(year_of(meta)) if lang == "en" and year_of(meta)
            else meta.get("date_label") or year_of(meta) or "")
    image, thumb = image_url(rec, century_of(meta))
    href = K.origin("photo" if rec["collection"] == "links" else century_of(meta)) + K.lang_path(record_path(rec), lang)
    if image:
        img = '<img src="%s" alt="%s" loading="lazy" decoding="async">' % (K.esc(thumb or image), K.esc(title))
    else:
        img = '<span class="card-noimg">%s</span>' % K.esc(title[:1])
    return ('<a class="s-card" href="%s">%s<div class="c"><b>%s</b><span>%s</span></div></a>'
            % (K.esc(href), img, K.esc(title), K.esc(year)))


def page_intro(lang, zh, en):
    return zh if lang == "zh" else en


def write_site(site_key, files):
    base = RELEASE / site_key
    hold = None
    if base.exists():
        import time

        # Keep the deploy copy's git metadata out of the recursive delete. Moving
        # it is instant even when pack files are large; deleting it is not.
        gitdir = base / ".git"
        if gitdir.exists():
            hold = base.parent / (base.name + ".git-hold")
            if hold.exists():
                shutil.rmtree(hold, ignore_errors=True)
            try:
                os.replace(gitdir, hold)
            except OSError:
                hold = None

        def _clear_readonly(func, path, _exc):
            # Git pack files under release copies can be read-only on Windows.
            try:
                os.chmod(path, 0o777)
                func(path)
            except OSError:
                pass

        for attempt in range(5):
            try:
                shutil.rmtree(base, onerror=_clear_readonly)
                if not base.exists():
                    break
            except PermissionError:
                time.sleep(1 + attempt)
        try:
            if base.exists():
                # Restore the parked git metadata before bailing out: a failed
                # cleanup must never leave release/<site>/.git parked in
                # <site>.git-hold, otherwise the repo loses its version history.
                if hold and hold.exists():
                    os.replace(hold, base / ".git")
                raise SystemExit("cannot clean release dir: %s" % base)
        finally:
            # Safety net: if the cleanup still succeeded after a failed restore,
            # or SystemExit fired above, never leave the metadata in the hold dir.
            if hold and hold.exists():
                os.replace(hold, base / ".git")
    base.mkdir(parents=True, exist_ok=True)
    if hold and hold.exists():
        try:
            os.replace(hold, base / ".git")
        except OSError as exc:
            # A silent failure here would leave release/<site> without .git
            # forever (later sync/commit would write without version history).
            raise SystemExit("cannot restore git metadata for %s: %s" % (base, exc))
    for rel, text in files.items():
        rel = str(rel).lstrip("/")
        if rel.endswith("/"):
            rel += "index.html"
        p = base / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    return len(files)


def build_assets(site_key):
    base = RELEASE / site_key / "assets"
    base.mkdir(parents=True, exist_ok=True)
    shutil.copy2(CORE / "assets" / "app.css", base / "app.css")
    shutil.copy2(CORE / "assets" / "ui.css", base / "ui.css")
    shutil.copy2(CORE / "assets" / "site.js", base / "site.js")
    shutil.copy2(CORE / "assets" / "home.js", base / "home.js")
    shutil.copy2(CORE / "static" / "static.css", base / "static.css")
    # history.css and hero-venus.jpg are dead weight (0 page references across
    # all 11 sites, verified 2026-12-15): do not copy them into the release.
    shutil.copy2(CORE / "static" / "home.css", base / "home.css")
    leaf_src = CORE / "leaf"
    leaf_dst = base / "leaf"
    leaf_dst.mkdir(parents=True, exist_ok=True)
    for p in leaf_src.glob("*.svg"):
        shutil.copy2(p, leaf_dst / p.name)
    diag_src = CORE / "static" / "diagrams"
    if diag_src.exists():
        diag_dst = base / "diagrams"
        diag_dst.mkdir(parents=True, exist_ok=True)
        for p in diag_src.glob("*.svg"):
            shutil.copy2(p, diag_dst / p.name)
    # Site-specific diagrams (for example the photography movements'
    # aperture / zone-system figures) are still canonical assets, even when
    # the legacy HTML that introduced them has been retired.
    site_diag = ROOT / "repos" / site_key / "assets" / "diagrams"
    if site_diag.is_dir():
        diag_dst = base / "diagrams"
        diag_dst.mkdir(parents=True, exist_ok=True)
        for p in site_diag.glob("*.svg"):
            shutil.copy2(p, diag_dst / p.name)
    if site_key in ("ai", "aiera"):
        img_src = ROOT / "repos" / site_key / "assets" / "img"
        if img_src.exists():
            shutil.copytree(img_src, base / "img", dirs_exist_ok=True)


def legal_body(lang):
    if lang == "en":
        return ("<h1 class='s-title'>Disclaimer</h1><section class='s-note'>"
                "<p>Frame &amp; Grain is a non-commercial index of historical images. "
                "Rights belong to the source institutions and rights holders. "
                "We do not sell images. Takedown requests are handled through the contact on chenhua.net.</p></section>")
    return ("<h1 class='s-title'>免责条款</h1><section class='s-note'>"
            "<p>尘画是非商业性的历史影像索引项目。影像权利归来源机构与权利人所有；"
            "本站不出售图片。下架与更正请求请通过 chenhua.net 公布的联系方式提出。</p></section>")


def build_legal(site_key, files):
    for lang in ("zh", "en"):
        path = "/legal/"
        title = "免责条款" if lang == "zh" else "Disclaimer"
        desc = "尘画免责条款与权利说明" if lang == "zh" else "Disclaimer and rights"
        body = "<main class='s-main'>" + legal_body(lang) + "</main>"
        files[K.lang_path(path, lang).lstrip("/") + "index.html"] = K.page(site_key, lang, path, title, desc, body)


def build_404(site_key, files):
    # Both language 404s use the shared page shell (appbar/tabbar/footer/
    # theme script) — the old hand-written zh page lacked navigation and a
    # path-sniffing script (audit P2-1).
    zh_body = """<main class="s-main" id="main" style="padding:12vh 24px;text-align:center">
<p style="letter-spacing:.2em;color:var(--dim)">404</p>
<h1 class="s-title">页面不存在</h1><p>站点已重建，请从图片库或搜索进入。</p>
<p><a class="s-btn" href="https://chenhua.net/images/">图片库</a> <a class="s-btn" href="https://chenhua.net/">主站</a></p>
</main>"""
    files["404.html"] = K.page(site_key, "zh", "/404.html", "404",
        "页面不存在——尘画影像索引。请从图片库或主站进入。", zh_body)
    en_body = """<main class="s-main" id="main" style="padding:12vh 24px;text-align:center">
<p style="letter-spacing:.2em;color:var(--dim)">404</p>
<h1 class="s-title">Page not found</h1><p>This site has been rebuilt. Please enter through the image library or search.</p>
<p><a class="s-btn" href="https://chenhua.net/images/">Image Library</a> <a class="s-btn" href="https://chenhua.net/">Home</a></p>
</main>"""
    files["en/404.html"] = K.page(site_key, "en", "/404.html", "404",
        "This page does not exist. Return to the image library or the home page.", en_body)


def sitemap(site_key, paths):
    entries = []
    for path in paths:
        for lang in ("zh", "en"):
            loc = K.page_url(site_key, path, lang)
            alt_zh = K.page_url(site_key, path, "zh")
            alt_en = K.page_url(site_key, path, "en")
            entries.append(
                "<url><loc>%s</loc><xhtml:link rel='alternate' hreflang='zh-CN' href='%s'/>"
                "<xhtml:link rel='alternate' hreflang='en' href='%s'/>"
                "<xhtml:link rel='alternate' hreflang='x-default' href='%s'/></url>"
                % (K.esc(loc), K.esc(alt_zh), K.esc(alt_en), K.esc(alt_zh))
            )
    return ('<?xml version="1.0" encoding="UTF-8"?>'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
            'xmlns:xhtml="http://www.w3.org/1999/xhtml">%s</urlset>' % "".join(entries))


def finish_site(site_key, files, paths):
    if "/legal/" not in paths:
        paths = list(paths) + ["/legal/"]
    files["robots.txt"] = "User-agent: *\nAllow: /\nSitemap: https://%s/sitemap.xml\n" % K.site_meta(site_key)["domain"]
    files["sitemap.xml"] = sitemap(site_key, paths)
    files[".nojekyll"] = ""
    files["CNAME"] = K.site_meta(site_key)["domain"] + "\n"
    build_legal(site_key, files)
    build_404(site_key, files)
    write_site(site_key, files)
    build_assets(site_key)
    # Count only published HTML pages, so the build log matches the manifest
    # and excludes robots.txt, sitemap.xml, CNAME, .nojekyll and other assets.
    return sum(1 for rel in files if rel.endswith(".html"))


# ---------------------------------------------------------------------------
# AI guide and AI image archive
# ---------------------------------------------------------------------------

AI_KICKER = ("方法层", "Method layer")
AI_ARCHIVE_KICKER = ("记录层", "Record layer")
AI_ORDER = {
    "methods": ["prompt-structure", "reading-ai-images", "disclosure", "model-drift"],
    "essays": ["why-aiera", "style-and-consent"],
    "stories": ["night-window-birth", "archive-boundary"],
    "compare": ["model-runs-coal-steel", "prompt-vs-camera"],
    "provenance": ["dust-and-light", "night-and-metal", "model-runs-coal-steel"],
    "images": ["light-dust", "dust-glass", "paper-iron", "plaster-brass", "leaf-mirror", "cloth-stone",
               "window-night", "coal-steel", "black-glass", "lamp-cloth", "wire-moon", "ash-salt"],
}

# v3.4 AI knowledge base sections. Each section has a fixed Chinese/English
# label; items are loaded from the content repo and rendered as knowledge
# articles (same k-article layout as the craft/history sites).
AI_KB = {
    "course": ("课程", "Course"),
    "learn": ("入门路径", "Learning paths"),
    "basics": ("基础概念", "Basics"),
    "models": ("模型图谱", "Models"),
    "tools": ("工具与引擎", "Tools"),
    "deploy": ("本地部署", "Deployment"),
    "quantize": ("量化与优化", "Quantization"),
    "prompt": ("提示词", "Prompts"),
    "align": ("跨平台对照", "Cross-platform"),
    "faults": ("排错与失败模式", "Troubleshooting"),
    "train": ("训练", "Training"),
    "agent": ("Agent 与工作流", "Agents"),
    "compliance": ("合规与法务", "Compliance"),
    "compare": ("对比", "Comparisons"),
    "glossary": ("术语词典", "Glossary"),
}
AI_KB_ORDER = ["course", "learn", "basics", "models", "tools", "deploy", "quantize",
               "prompt", "align", "faults", "train", "agent", "compliance", "compare", "glossary"]
AI_KB_KICKER = "知识库"
AI_KB_KICKER_EN = "Knowledge Base"
AI_COURSE_KICKER = "课程"
AI_COURSE_KICKER_EN = "Course"
AI_LEARN_KICKER = "入门路径"
AI_LEARN_KICKER_EN = "Learning paths"


def ai_sorted(items, section):
    order = AI_ORDER.get(section, [])
    return sorted(items, key=lambda it: order.index(it["meta"]["id"]) if it["meta"]["id"] in order else 99)


def ai_load(section):
    root = AI / section
    out = []
    if not root.exists():
        return out
    for p in sorted(root.rglob("*.md")):
        meta, body = K.read_md(p)
        if not meta:
            continue
        meta.setdefault("id", p.stem)
        out.append({"meta": meta, "body": body, "path": p})
    return out


def ai_title(meta, lang, fallback=""):
    return K.pick(meta, "title", lang, fallback or meta.get("id", ""))


def clean_alt(value):
    """Turn a Wikimedia file name (「File:Foo.png」) into a readable alt.

    Screen readers read the raw file name as noise (audit P1-1/P2-2, 124
    pages). Strip the File: prefix and the extension; keep the rest.
    """
    text = str(value or "").strip()
    if text.startswith("File:"):
        text = text[len("File:"):]
    text = re.sub(r"\.(png|jpe?g|gif|svg|webp|tiff?|pdf)$", "", text, flags=re.I)
    text = re.sub(r"\s+", " ", text).strip(" ·-")
    return text


def ai_dek(meta, lang):
    return K.pick(meta, "dek", lang, "")


# ---------------------------------------------------------------------------
# Course (/course/) — the staged, progressive lesson spine.
# ---------------------------------------------------------------------------

COURSE = AI / "course"
AI_ENTRY_SECTIONS = ("basics", "models", "tools", "deploy", "quantize", "prompt",
                     "align", "faults", "train", "agent", "compliance", "compare", "glossary")
AI_LINKABLE = set(AI_ENTRY_SECTIONS + ("learn", "methods", "essays", "stories", "provenance"))
AI_LINKABLE_LABEL = {
    "learn": "路线", "methods": "方法", "essays": "随笔", "stories": "故事", "provenance": "来源记录",
}

# G0：多站通用课程层配置。站点接入时只登记一组 spec（仓、课程目录、URL 前缀、
# 词条白名单），渲染函数全部通过 spec 取数据，不再把 AI 写死。
COURSE_SPECS = {}


def register_course_site(site, repo, course_dir, href_base="/course/", **options):
    """Register a course site for the shared renderer (G0 multi-site)."""
    spec = {
        "site": site,
        "repo": Path(repo),
        "course": Path(course_dir),
        "href_base": href_base if href_base.endswith("/") else href_base + "/",
        "entry_sections": tuple(options.get("entry_sections", ())),
        "kb_labels": dict(options.get("kb_labels", {})),
        "linkable": set(options.get("linkable", ())),
        "linkable_label": dict(options.get("linkable_label", {})),
        "title_fn": options.get("title_fn", lambda meta, lang: K.pick(meta, "title", lang, meta.get("id", ""))),
        "entry_index_base": options.get("entry_index_base", "/%s/"),
        "entry_section": options.get("entry_section"),
    }
    COURSE_SPECS[site] = spec
    return spec


def get_course_spec(site="ai"):
    if site not in COURSE_SPECS:
        raise KeyError("course site not registered: %s" % site)
    return COURSE_SPECS[site]


AI_COURSE_SPEC = register_course_site(
    "ai", AI, AI / "course", "/course/",
    entry_sections=AI_ENTRY_SECTIONS, kb_labels=AI_KB,
    linkable=AI_LINKABLE, linkable_label=AI_LINKABLE_LABEL,
    title_fn=ai_title,
)
PHOTO_HISTORY_SPEC = register_course_site(
    "photo", PHOTO, PHOTO / "history_course", "/course/",
    kicker=("摄影通史", "Photography history"),
    back_label=("返回通史", "Back to the course"),
    entry_section="history",
)
PHOTO_CRAFT_SPEC = register_course_site(
    "photography", PHOTO, PHOTO / "craft_course", "/course/",
    kicker=("摄影全科课程", "Photography course"),
    routes_label=("按目标选路线", "Pick a route by goal"),
    back_label=("返回课程", "Back to course"),
    entry_section="craft",
)
PAINT_LEARN_SPEC = register_course_site(
    "painting", PAINT, PAINT / "craft_course", "/course/",
    kicker=("学画画课程", "Painting course"),
    back_label=("返回课程", "Back to course"),
    entry_section="craft",
)


def load_course_dir(course_dir):
    """Load every md under a course directory (generic, repo-agnostic)."""
    out = []
    course_dir = Path(course_dir)
    if not course_dir.exists():
        return out
    for p in sorted(course_dir.rglob("*.md")):
        meta, body = K.read_md(p)
        if not meta or meta.get("kind") not in (None, "lesson"):
            continue
        meta.setdefault("id", p.stem)
        out.append({"meta": meta, "body": body, "path": p})
    return out


def course_stages(spec=None):
    """The stage spine (title/goal per stage), the single source of truth."""
    spec = spec or AI_COURSE_SPEC
    return json.loads((Path(spec["course"]) / "stages.json").read_text(encoding="utf-8"))


def course_lessons(spec=None):
    """Lessons in course order, each with the stage object attached."""
    spec = spec or AI_COURSE_SPEC
    stages = course_stages(spec)["stages"]
    items = load_course_dir(spec["course"])
    for it in items:
        m = it["meta"]
        m["stage_obj"] = next((s for s in stages if s["n"] == m.get("stage")), None)
    items.sort(key=lambda it: (it["meta"].get("stage") or 0, it["meta"].get("order") or 0))
    return items


def course_lesson_href(meta, lang, spec=None):
    spec = spec or AI_COURSE_SPEC
    return K.lang_path("%s%s.html" % (spec["href_base"], meta["id"]), lang)


def course_lesson_link(it, lang, spec=None):
    spec = spec or AI_COURSE_SPEC
    meta = it["meta"]
    title = spec["title_fn"](meta, lang)
    return ('<a class="course-lesson" href="%s"><span class="cl-no">%s-%d</span>'
            '<span class="cl-title">%s</span></a>'
            % (K.esc(course_lesson_href(meta, lang, spec)), meta.get("stage"), meta.get("order"),
               K.esc(title)))


def course_stage_cards(items, lang, spec=None):
    """Stage cards for /course/index.html (stage card + ordered lesson list)."""
    spec = spec or AI_COURSE_SPEC
    stages = course_stages(spec)["stages"]
    out = []
    for s in stages:
        lessons = [it for it in items if it["meta"].get("stage") == s["n"]]
        body = "".join(
            course_lesson_link(it, lang, spec) for it in lessons)
        out.append(
            '<section class="course-stage" id="stage-%d"><header class="cs-head"><span class="cs-no">%s</span>'
            '<h2 class="cs-title">%s</h2><p class="cs-goal">%s</p></header>'
            '<div class="cs-lessons">%s</div></section>'
            % (s["n"], K.esc(str(s["n"])), K.esc(K.pick(s, "title", lang, "")),
               K.esc(K.pick(s, "goal", lang, "")), body))
    return "".join(out)


def course_nav_links(items, meta):
    """Previous / next lesson links, ordered within each stage."""
    stage = meta.get("stage")
    order = meta.get("order")
    prev_lesson = next_lesson = None
    for it in items:
        key = (it["meta"].get("stage") or 0, it["meta"].get("order") or 0)
        if key == (stage, order):
            continue
        if key < (stage, order):
            if prev_lesson is None or key > (prev_lesson["meta"].get("stage") or 0,
                                             prev_lesson["meta"].get("order") or 0):
                prev_lesson = it
        elif key > (stage, order):
            if next_lesson is None or key < (next_lesson["meta"].get("stage") or 0,
                                             next_lesson["meta"].get("order") or 0):
                next_lesson = it
    return prev_lesson, next_lesson


def course_list_block(label_zh, label_en, ids, lang, ref_index=None, spec=None):
    """A labelled list of links to entries/lessons/prereqs.

    ``ref_index`` maps a ref id to ``(base_path, meta)``; refs not in it fall
    back to section index links (legacy) and unknown ids are dropped.
    """
    spec = spec or AI_COURSE_SPEC
    links = []
    for ref in ids:
        if ref_index and ref in ref_index:
            base, meta = ref_index[ref]
            links.append('<a href="%s">%s</a>' % (
                K.esc(K.lang_path(base, lang)), K.esc(spec["title_fn"](meta, lang))))
        elif ref in spec["linkable"]:
            entry_sections = spec["entry_sections"]
            kb_labels = spec["kb_labels"]
            label = (kb_labels[ref][0 if lang == "zh" else 1]
                     if ref in entry_sections and ref in kb_labels
                     else spec["linkable_label"].get(ref, ref))
            links.append('<a href="%s">%s</a>' % (
                K.esc(K.lang_path(spec["entry_index_base"] % ref, lang)), K.esc(label)))
    if not links:
        return ""
    return '<p class="course-refs"><span class="cr-label">%s</span> %s</p>' % (
        K.esc(label_zh if lang == "zh" else label_en), " · ".join(links))


def course_objective_block(meta, lang):
    objs = K.pick(meta, "objectives", lang, []) or []
    items = "".join("<li>%s</li>" % K.esc(o) for o in objs)
    return ('<div class="course-goals"><h2>%s</h2><ul>%s</ul></div>'
            % (K.esc("本课目标" if lang == "zh" else "What you will learn"), items))


def course_practice_block(meta, lang):
    pr = K.pick(meta, "practice", lang, []) or []
    items = "".join("<li>%s</li>" % K.esc(p) for p in pr)
    return ('<div class="course-practice"><h2>%s</h2><ul>%s</ul></div>'
            % (K.esc("练习任务" if lang == "zh" else "Practice"), items))


def course_checklist_block(meta, lang):
    ck = K.pick(meta, "checklist", lang, []) or []
    items = "".join("<li>%s</li>" % c for c in ck)
    return ('<div class="course-check"><h2>%s</h2><ul>%s</ul></div>'
            % (K.esc("自检清单" if lang == "zh" else "Self-check"), items))


def entry_backlinks(lessons, valid_ids=None):
    """entry id -> ordered list of (stage, order, lesson id)."""
    back = {}
    for it in lessons:
        meta = it["meta"]
        for ref in meta.get("entries") or []:
            if valid_ids is None or ref in valid_ids:
                back.setdefault(ref, []).append(meta)
    return back


def entry_backlink_block(ref, metas, lang, spec=None):
    spec = spec or AI_COURSE_SPEC
    if not metas:
        return ""
    links = []
    for meta in sorted(metas, key=lambda m: (m.get("stage") or 0, m.get("order") or 0)):
        links.append('<a href="%s">%s-%d %s</a>'
                     % (K.esc(course_lesson_href(meta, lang, spec)), meta.get("stage"), meta.get("order"),
                        K.esc(spec["title_fn"](meta, lang))))
    label = "本词条出现在课程" if lang == "zh" else "Used in the course"
    return ('<div class="course-back"><h2>%s</h2><p class="cb-list">%s</p></div>'
            % (K.esc(label), " · ".join(links)))


def lesson_image_block(meta, lang):
    image = meta.get("image") or ""
    if not image:
        return ""
    alt = K.pick(meta, "image_alt", lang, "") or meta.get("id", "")
    credit = K.pick(meta, "image_credit", lang, "")
    cap = '<figcaption>%s%s</figcaption>' % (K.esc(alt), (" · " + K.esc(credit)) if credit else "")
    return ('<figure class="lesson-hero"><img src="%s" alt="%s" loading="lazy" decoding="async">%s</figure>'
            % (K.esc(image), K.esc(alt), cap))


def build_course_pages(site_key, spec, routes=None, ref_index=None,
                       index_desc_zh="", index_desc_en="", courses=None):
    """G0 通用课程层：为一站渲染 /course/index.html 与每课双语页。

    ``spec`` 来自 register_course_site；``routes`` 为路线页条目（可选），
    ``ref_index`` 为词条/课程引用表（可选，供 entries/prereq 渲染）。
    返回 (files, paths)，可并入 build_content_site 的 finish_site。
    """
    files, paths = {}, []
    lessons = course_lessons(spec)
    if not lessons:
        return files, paths
    if ref_index is None:
        # 自动收集站点词条（repo 下非课程目录的 md），供 entries/prereq 解析。
        ref_index = {}
        for p in Path(spec["repo"]).rglob("*.md"):
            if any("course" in part for part in p.parts):
                continue
            try:
                rel = p.relative_to(Path(spec["repo"]))
            except Exception:
                continue
            if spec.get("entry_section") and rel.parts[0] != spec["entry_section"]:
                continue
            meta, _ = K.read_md(p)
            if not meta or not meta.get("id"):
                continue
            base_dir = rel.parent.as_posix()
            base_path = ("/%s/%s.html" % (base_dir, meta["id"])) if base_dir != "." else ("/%s.html" % meta["id"])
            ref_index.setdefault(meta["id"], (base_path, meta))
        for it in lessons:
            m = it["meta"]
            ref_index[m["id"]] = ("%s%s.html" % (spec["href_base"], m["id"]), m)
    stages = course_stages(spec)
    title = K.pick(stages, "title", "zh", spec.get("title_zh", "课程"))
    title_en = K.pick(stages, "title", "en", spec.get("title_en", "Course"))
    route_label = spec.get("routes_label", ("按目标选路线", "Pick a route by goal"))
    kicker = spec.get("kicker", ("课程", "Course"))
    back_label = spec.get("back_label", ("返回课程", "Back to course"))

    for lang in ("zh", "en"):
        t = title if lang == "zh" else title_en
        route_cards = ""
        if routes:
            cards = []
            for it in routes:
                m = it["meta"]
                cards.append('<a class="s-card" href="%s"><div class="c"><b>%s</b><span>%s</span></div></a>'
                             % (K.esc(K.lang_path("/%s/%s.html" % (spec.get("routes_section", "learn"), m.get("id")), lang)),
                                K.esc(spec["title_fn"](m, lang)), K.esc(K.pick(m, "dek", lang, ""))))
            route_cards = ('<section class="course-routes"><h2>%s</h2><div class="s-grid">%s</div></section>'
                           % (K.esc(route_label[0 if lang == "zh" else 1]), "".join(cards)))
        body = ('<main class="s-main course-main" data-course-site="%s"><div class="s-kicker">%s</div><h1 class="s-title">%s</h1>'
                '<p class="s-lede">%s</p>%s%s</main>'
                % (K.esc(site_key), K.esc(kicker[0 if lang == "zh" else 1]), K.esc(t),
                   K.esc(K.pick(stages, "intro", lang, "")),
                   course_stage_cards(lessons, lang, spec), route_cards))
        desc = index_desc_zh if lang == "zh" else index_desc_en
        files[K.lang_path("/course/", lang).lstrip("/") + "index.html"] = K.page(
            site_key, lang, "/course/", "%s · %s" % (t, spec.get("index_title_suffix", ("学习地图", "Course map"))[0 if lang == "zh" else 1]),
            desc or K.pick(stages, "intro", lang, ""), body)
    paths.append("/course/")

    for it in lessons:
        meta = it["meta"]
        lid = meta["id"]
        path = "%s%s.html" % (spec["href_base"], lid)
        paths.append(path)
        for lang in ("zh", "en"):
            body_text = K.lang_section(it["body"], lang)
            html_body = K.md_to_html(body_text)
            html_body = html_body.replace("<h3>", "<h2>").replace("</h3>", "</h2>")
            stage_obj = meta.get("stage_obj") or {}
            kick = "%s · %s" % (kicker[0 if lang == "zh" else 1],
                                K.pick(stage_obj, "title", lang, ""))
            prev_l, next_l = course_nav_links(lessons, meta)
            nav_links = []
            if prev_l:
                nav_links.append('<a class="course-nav" href="%s">← %s</a>'
                                 % (K.esc(course_lesson_href(prev_l["meta"], lang, spec)),
                                    K.esc(spec["title_fn"](prev_l["meta"], lang))))
            if next_l:
                nav_links.append('<a class="course-nav" href="%s">%s →</a>'
                                 % (K.esc(course_lesson_href(next_l["meta"], lang, spec)),
                                    K.esc(spec["title_fn"](next_l["meta"], lang))))
            nav = '<div class="course-nav">%s</div>' % "".join(nav_links) if nav_links else ""
            refs = course_list_block("关联词条", "Related entries", meta.get("entries") or [], lang, ref_index, spec)
            prereq = course_list_block("先修", "Prerequisites", meta.get("prereq") or [], lang, ref_index, spec)
            body = ('<main class="s-main k-article lesson-page" data-course-site="%s">'
                    '<div class="s-kicker">%s</div><h1 class="s-title">%s</h1>'
                    '<p class="k-dek">%s</p>%s%s'
                    '<div class="k-body">%s</div>'
                    '%s%s'
                    '<p class="s-note"><a href="%s">%s</a></p></main>'
                    % (K.esc(site_key), K.esc(kick), K.esc(spec["title_fn"](meta, lang)),
                       K.esc(K.pick(meta, "dek", lang, "")), lesson_image_block(meta, lang),
                       course_objective_block(meta, lang), html_body,
                       course_practice_block(meta, lang), course_checklist_block(meta, lang),
                       K.esc(K.lang_path("/course/", lang)),
                       K.esc(back_label[0 if lang == "zh" else 1])))
            body = body.replace("</main>", nav + refs + prereq + "</main>")
            files[K.lang_path(path, lang).lstrip("/")] = K.page(
                site_key, lang, path, spec["title_fn"](meta, lang),
                K.pick(meta, "dek", lang, ""), body, image=meta.get("image", ""))
    return files, paths


def ai_lede(item, lang):
    return ai_dek(item["meta"], lang) or first_para(item["body"], lang) or ai_title(item["meta"], lang)


def ai_card(href, title, desc="", image="", lang="zh", alt=""):
    img = ""
    if image:
        # Content images must carry a readable alt (audit P1-1); empty alt is
        # only acceptable for decorative marks (handled by the caller).
        img = ('<img src="%s" alt="%s" loading="lazy" decoding="async" '
               'style="width:100%%;aspect-ratio:4/5;object-fit:cover;border-radius:8px;display:block">'
               % (K.esc(image), K.esc(alt or title)))
    sub = "<span>%s</span>" % K.esc(desc) if desc else ""
    return ('<a class="s-card" href="%s">%s<div class="c"><b>%s</b>%s</div></a>'
            % (K.esc(href), img, K.esc(title), sub))


def ai_article_cards(section, items, lang):
    cards = []
    for it in items:
        meta = it["meta"]
        path = "/%s/%s.html" % (section, meta["id"])
        cards.append(ai_card(K.lang_path(path, lang), ai_title(meta, lang),
                             ai_dek(meta, lang)))
    return "".join(cards)


def ai_image_href(meta, lang):
    return K.page_url("aiera", "/image/%s.html" % meta["id"], lang)


def ai_recipe_image(meta):
    return "/assets/img/%s.jpg" % (meta.get("image_id") or meta["id"])


def ai_series_href(meta, lang):
    return K.page_url("aiera", "/series/%s.html" % meta["id"], lang)


def ai_meta_rows(meta, lang, series_names=None):
    rows = []
    en_values = {
        "2026-12 接口版本": "2026-12 API version",
        "部分：seed 与采样器未由接口回传": "Partial: seed and sampler were not returned by the API",
        "AI 生成 · 非历史记录": "AI-generated · not a historical record",
    }
    def add(zh, en, key):
        v = meta.get(key)
        if v in (None, "", []):
            return
        if lang == "en":
            v = meta.get(key + "_en") or en_values.get(str(v), v)
        rows.append((zh, en, v))
    add("系列", "Series", "series")
    add("年份", "Year", "year")
    add("模型", "Model", "model")
    add("模型版本", "Model version", "model_version")
    add("尺寸", "Dimensions", "dimensions")
    add("输出尺寸", "Output size", "size")
    add("生成日期", "Generated", "created")
    add("许可", "Licence", "license")
    add("可复现性", "Reproducibility", "reproducibility")
    add("权利状态", "Rights", "rights_status")
    # rights_status is an enum; translate it on English pages too.
    rows = [(zh, en, EN_RIGHTS.get(str(v), v) if (lang == "en" and zh == "权利状态") else v)
            for zh, en, v in rows]
    out = []
    for zh, en, v in rows:
        if zh == "系列" and series_names and v in series_names:
            v = series_names[v]
        out.append("<div><b>%s%s</b>%s</div>" % (K.esc(zh if lang == "zh" else en),
                                                 "：" if lang == "zh" else ": ",
                                                 K.esc(str(v))))
    return "".join(out)


def ai_prompt_block(meta, lang):
    p = K.pick(meta, "prompt", lang, "")
    n = K.pick(meta, "negative", lang, "")
    if not p:
        return ""
    neg = ('<p><b>%s</b></p><pre style="white-space:pre-wrap;overflow-wrap:anywhere">%s</pre>'
           % ("负向提示词" if lang == "zh" else "Negative prompt", K.esc(n))) if n else ""
    return ('<div class="s-prompt"><h2>%s</h2>'
            '<pre style="white-space:pre-wrap;overflow-wrap:anywhere">%s</pre>%s</div>'
            % ("提示词" if lang == "zh" else "Prompt", K.esc(p), neg))


def ai_image_jsonld(meta, lang, path):
    data = {
        "@context": "https://schema.org",
        "@type": "ImageObject",
        "name": ai_title(meta, lang),
        "description": K.pick(meta, "alt", lang, "") or ai_title(meta, lang),
        "contentUrl": "https://aiera.chenhua.net" + str(meta.get("image", "")),
        "mainEntityOfPage": K.page_url("aiera", path, lang),
        "datePublished": str(meta.get("created", "")),
        "encodingFormat": "image/jpeg",
        "width": 1373,
        "height": 1717,
        "creator": {"@type": "Organization", "name": "尘画 / Frame & Grain"},
        "creditText": "AI-generated image · Seedream · 尘画",
        "license": str(meta.get("license_url") or "https://creativecommons.org/licenses/by/4.0/"),
        "additionalProperty": [
            {"@type": "PropertyValue", "name": "model", "value": str(meta.get("model", ""))},
            {"@type": "PropertyValue", "name": "modelVersion", "value": str(meta.get("model_version", ""))},
            {"@type": "PropertyValue", "name": "disclosure", "value": K.pick(meta, "disclosure", lang, "")},
        ],
    }
    return '<script type="application/ld+json">%s</script>' % json.dumps(data, ensure_ascii=False)


def ai_kb_card(section, meta, lang):
    zh, en = AI_KB[section]
    return ai_card(K.lang_path("/%s/%s.html" % (section, meta["id"]), lang),
                   ai_title(meta, lang), ai_dek(meta, lang), meta.get("image", ""),
                   alt=clean_alt(K.pick(meta, "image_alt", lang, "")) or ai_title(meta, lang))


def ai_kb_hero(meta, lang):
    """Render the hero figure for a knowledge-base article when meta has image fields.

    meta.image: site-relative path (e.g. /assets/img/ai/diffusion-model.jpg)
    meta.image2: optional second image (models entries carry two).
    meta.image_alt_zh/en, meta.image_credit_zh/en, meta.image_source (URL) optional.
    Returns "" when no image is set.
"""
    def one(key):
        image = meta.get(key)
        if not image:
            return ""
        alt = clean_alt(K.pick(meta, "image_alt", lang, "")) or ai_title(meta, lang)
        # Credit lines are author names + licence codes (language-neutral);
        # guide md only carries image_credit_zh, so en falls back to it
        # (audit P0-C: en figcaptions were missing the licence notice).
        credit = K.pick(meta, "image_credit", lang, "") or K.pick(meta, "image_credit", "zh", "")
        source = meta.get("image_source") or ""
        cap_parts = [K.esc(alt)]
        if credit:
            cap_parts.append("· " + K.esc(credit))
        if source:
            cap_parts.append('· <a href="%s" rel="noopener" target="_blank">%s</a>'
                             % (K.esc(source), "来源" if lang == "zh" else "Source"))
        return ('<figure class="k-figure kb-hero"><img src="%s" alt="%s" loading="lazy" decoding="async">'
                '<figcaption>%s</figcaption></figure>'
                % (K.esc(image), K.esc(alt), " ".join(cap_parts)))

    return one("image") + one("image2")


def build_ai_site():
    methods = ai_sorted(ai_load("methods"), "methods")
    essays = ai_sorted(ai_load("essays"), "essays")
    stories = ai_sorted(ai_load("stories"), "stories")
    compares = ai_sorted(ai_load("compare"), "compare")
    provs = ai_sorted(ai_load("provenance"), "provenance")
    recipes = ai_sorted(ai_load("recipes"), "images")
    images = ai_sorted(ai_load("images"), "images")
    series = ai_load("series")
    kb = {sec: ai_sorted(ai_load(sec), sec) for sec in AI_KB_ORDER if sec != "course"}
    kb_count = sum(len(v) for v in kb.values())
    lessons = course_lessons()
    lesson_count = len(lessons)
    # Resolve course refs: knowledge entries (all sections + methods/essays/
    # stories/compare/provenance) and lesson ids (for prerequisites).
    ref_index = {}
    for sec in AI_KB_ORDER:
        if sec == "course":
            continue
        for it in kb[sec]:
            m = it["meta"]
            ref_index[m["id"]] = ("/%s/%s.html" % (sec, m["id"]), m)
    for sec, arr in (("methods", methods), ("essays", essays), ("stories", stories),
                     ("compare", compares), ("provenance", provs)):
        for it in arr:
            m = it["meta"]
            ref_index.setdefault(m["id"], ("/%s/%s.html" % (sec, m["id"]), m))
    entry_ids = set(ref_index)
    for it in lessons:
        m = it["meta"]
        ref_index[m["id"]] = ("/course/%s.html" % m["id"], m)
    backlinks = entry_backlinks(lessons, entry_ids)

    files = {}
    paths = ["/", "/methods/", "/essays/", "/stories/", "/compare/", "/recipes/", "/provenance/"]

    for lang in ("zh", "en"):
        title = "AI 画图" if lang == "zh" else "AI Images"
        desc = ("AI 生成图像的方法、配方与声明；生成图与历史记录严格分开。"
                if lang == "zh" else
                "Methods, recipes and disclosure for AI-generated images; generated images are kept apart from historical records.")
        stats = ("%d 条影像记录 · %d 份配方 · %d 篇文章 · %d 份来源记录 · %d 节课程 · %d 篇知识库条目" % (len(images), len(recipes), len(methods) + len(essays) + len(stories) + len(compares), len(provs), lesson_count, kb_count)
                 if lang == "zh" else
                 "%d image records · %d recipes · %d essays · %d provenance records · %d course lessons · %d knowledge-base entries" % (len(images), len(recipes), len(methods) + len(essays) + len(stories) + len(compares), len(provs), lesson_count, kb_count))
        feature = next((x for x in images if x["meta"].get("id") == "light-dust"), images[0] if images else None)
        hero_media = ""
        hero_link = "https://aiera.chenhua.net/%s" % ("en/" if lang == "en" else "")
        if feature:
            hero_media = ('<div class="hd-hero-media"><img src="%s" alt="%s" '
                          'fetchpriority="high" decoding="async"></div>'
                          % (K.esc(feature["meta"].get("image", "")),
                             K.esc(K.pick(feature["meta"], "alt", lang, ""))))
            hero_link = ai_image_href(feature["meta"], lang)
        hero = ('<section class="hd-hero ai-hero">%s<div class="hd-hero-in">'
                '<div class="hd-kicker">%s</div><h1>%s</h1>'
                '<p class="hd-dek">%s</p><div class="hd-meta"><span>%s</span></div>'
                '<div class="hd-actions"><a class="hd-btn gold" href="%s">%s <span class="ar">→</span></a>'
                '<a class="hd-btn ghost" href="#methods">%s</a></div></div></section>'
                % (hero_media, K.esc(AI_KICKER[0 if lang == "zh" else 1]),
                   K.esc(title),
                   K.esc("从方法到作品：把提示词、失败与可复现边界一起放在台面上。"
                         if lang == "zh" else
                         "From method to image: prompts, failures, and the limits of reproducibility, laid out in the open."),
                   K.esc(stats),
                   K.esc(hero_link),
                   K.esc("进入 AI 影像库" if lang == "zh" else "Enter the AI image archive"),
                   K.esc("先看方法" if lang == "zh" else "Start with methods")))
        course_intro = course_stages()
        body = ('<main class="hd ai-home">%s<div class="s-main ai-main">'
                '<h2 id="course">%s</h2><p class="s-lede">%s</p>'
                '<div class="course-mini">%s</div>'
                '<p class="hd-actions"><a class="hd-btn gold" href="%s">%s</a></p>'
                '<p class="s-note">%s</p>'
                '<h2 id="kb">%s</h2><div class="s-grid">%s</div>'
                '<h2 id="methods">%s</h2><div class="s-grid">%s</div>'
                '<h2>%s</h2><div class="s-grid">%s</div>'
                '<h2>%s</h2><div class="s-grid">%s</div>'
                '<p class="s-note"><a href="https://aiera.chenhua.net/%s">%s</a></p></div></main>'
                % (hero,
                   K.esc("AI 画图课程" if lang == "zh" else "The AI image course"),
                   K.esc(K.pick(course_intro, "intro", lang, "")),
                   "".join('<a class="course-mini-card" href="%s#stage-%d"><span class="cm-no">%d</span>'
                           '<span class="cm-title">%s</span><span class="cm-count">%s</span></a>'
                           % (K.esc(K.lang_path("/course/", lang)), s["n"], s["n"],
                              K.esc(K.pick(s, "title", lang, "")),
                              K.esc("%d 课" % s["lessons"] if lang == "zh" else "%d lessons" % s["lessons"]))
                           for s in course_intro["stages"]),
                   K.esc(K.lang_path("/course/", lang)),
                   K.esc("查看学习地图" if lang == "zh" else "View the course map"),
                   K.esc("从方法到作品：把提示词、失败与可复现边界一起放在台面上；本页只讲方法与声明，具体影像、提示词与配方在 AI 影像库。"
                         if lang == "zh" else
                         "From method to image: prompts, failures, and the limits of reproducibility, laid out in the open; images, prompts and recipes live in the AI archive."),
                   "词条库 · 速查" if lang == "zh" else "Reference · quick lookup",
                   "".join('<a class="s-card" href="%s"><div class="c"><b>%s</b><span>%s</span></div></a>'
                           % (K.esc(K.lang_path("/%s/" % sec, lang)), K.esc(AI_KB[sec][0 if lang == "zh" else 1]),
                              K.esc("%d 篇" % len(kb[sec]) if lang == "zh" else "%d items" % len(kb[sec])))
                           for sec in AI_KB_ORDER if sec != "course" and kb[sec]),
                   "方法" if lang == "zh" else "Methods", ai_article_cards("methods", methods, lang),
                   "配方" if lang == "zh" else "Recipes",
                   "".join(ai_card(K.lang_path("/recipes/%s.html" % it["meta"]["id"], lang),
                                   ai_title(it["meta"], lang).replace(" · 配方", "").replace(" · Recipe", ""),
                                   ai_dek(it["meta"], lang), ai_recipe_image(it["meta"]),
                                   alt=clean_alt(K.pick(it["meta"], "image_alt", lang, "")) or ai_title(it["meta"], lang))
                           for it in recipes),
                   "随笔、故事与比较" if lang == "zh" else "Essays, stories and comparisons",
                   ai_article_cards("essays", essays, lang) + ai_article_cards("stories", stories, lang) + ai_article_cards("compare", compares, lang),
                   "来源与复现记录" if lang == "zh" else "Provenance records",
                   ai_article_cards("provenance", provs, lang)))
        files[K.lang_path("/", lang).lstrip("/") + "index.html"] = K.page(
            "ai", lang, "/", title, desc, body,
            extra_head='<link rel="stylesheet" href="/assets/home.css?v=%s">' % K.BUILD_ID)

        for section, items, zh, en in (
                ("methods", methods, "方法", "Methods"),
                ("essays", essays, "随笔", "Essays"),
                ("stories", stories, "故事", "Stories"),
                ("compare", compares, "比较", "Comparisons"),
                ("provenance", provs, "来源记录", "Provenance"),
                ("recipes", recipes, "配方", "Recipes")):
            cards = []
            for it in items:
                meta = it["meta"]
                path = "/%s/%s.html" % (section, meta["id"])
                cards.append(ai_card(K.lang_path(path, lang), ai_title(meta, lang),
                                     ai_dek(meta, lang), ai_recipe_image(meta) if section == "recipes" else meta.get("image", ""),
                                     alt=clean_alt(K.pick(meta, "image_alt", lang, "")) or ai_title(meta, lang)))
            body = ('<main class="s-main"><div class="s-kicker">%s</div><h1 class="s-title">%s</h1>'
                    '<p class="s-lede">%s</p><div class="s-grid">%s</div></main>'
                    % (K.esc(zh if lang == "zh" else en), K.esc(zh if lang == "zh" else en),
                       K.esc("%d 篇" % len(items) if lang == "zh" else "%d items" % len(items)),
                       "".join(cards)))
            files[K.lang_path("/%s/" % section, lang).lstrip("/") + "index.html"] = K.page(
                "ai", lang, "/%s/" % section, "%s · %s" % (title, zh if lang == "zh" else en),
                "%s · %s" % (title, zh if lang == "zh" else en), body)

        # Course index page (/course/): stage cards + routes entry.
        if lang == "zh":
            course_desc = "AI 画图课程 · 九阶段循序渐进，每课带目标、练习与自检。"
        else:
            course_desc = "The AI image course · nine stages, each lesson with goals, practice and a self-check."
        routes = kb.get("learn") or []
        route_cards = "".join(
            ai_card(K.lang_path("/learn/%s.html" % it["meta"]["id"], lang),
                    ai_title(it["meta"], lang), ai_dek(it["meta"], lang),
                    alt=clean_alt(K.pick(it["meta"], "image_alt", lang, "")) or ai_title(it["meta"], lang))
            for it in routes)
        course_body = (
            '<main class="s-main course-main"><div class="s-kicker">%s</div><h1 class="s-title">%s</h1>'
            '<p class="s-lede">%s</p>%s'
            '<section class="course-routes"><h2>%s</h2><div class="s-grid">%s</div></section>'
            '<p class="s-note"><a href="%s">%s</a></p></main>'
            % (K.esc(AI_COURSE_KICKER if lang == "zh" else AI_COURSE_KICKER_EN),
               K.esc(K.pick(course_intro, "title", lang, "")),
               K.esc(K.pick(course_intro, "intro", lang, "")),
               course_stage_cards(lessons, lang),
               K.esc("按目标选路线" if lang == "zh" else "Pick a route by goal"), route_cards,
               K.esc(K.lang_path("/learn/", lang)),
               K.esc("全部入门路径" if lang == "zh" else "All learning paths")))
        files[K.lang_path("/course/", lang).lstrip("/") + "index.html"] = K.page(
            "ai", lang, "/course/", "%s · %s" % (title, K.pick(course_intro, "title", lang, "")),
            course_desc, course_body)
        paths.append("/course/")

        # Knowledge-base section index pages (v3.4).
        for sec in AI_KB_ORDER:
            if sec == "course":
                continue
            items = kb[sec]
            if not items:
                continue
            paths.append("/%s/" % sec)
            zh, en = AI_KB[sec]
            cards = "".join(ai_kb_card(sec, it["meta"], lang) for it in items)
            if sec == "learn":
                lede = ("六条入门路线，按目标选一条，每课带练习与自检。"
                        if lang == "zh" else
                        "Six learning paths: pick one by goal; every lesson carries practice and a self-check.")
            else:
                lede = ("AI 生图知识库 · 从入门到本地部署与排错，逐条带来源与适用条件。"
                        if lang == "zh" else
                        "AI image knowledge base: from learning paths to local deployment and troubleshooting, each entry with sources and conditions.")
            body = ('<main class="s-main"><div class="s-kicker">%s</div><h1 class="s-title">%s</h1>'
                    '<p class="s-lede">%s</p><div class="s-grid">%s</div></main>'
                    % (K.esc(zh if lang == "zh" else en), K.esc(zh if lang == "zh" else en),
                       K.esc("%d 篇" % len(items) if lang == "zh" else "%d items" % len(items)), cards))
            files[K.lang_path("/%s/" % sec, lang).lstrip("/") + "index.html"] = K.page(
                "ai", lang, "/%s/" % sec, "%s · %s" % (title, zh if lang == "zh" else en), lede, body)

    for section, items in (("methods", methods), ("essays", essays), ("stories", stories),
                           ("compare", compares), ("provenance", provs)):
        for it in items:
            meta = it["meta"]
            path = "/%s/%s.html" % (section, meta["id"])
            paths.append(path)
            for lang in ("zh", "en"):
                # ### section headings must not jump the h1 (audit P1-5).
                body_html = K.md_to_html(K.lang_section(it["body"], lang))
                body_html = body_html.replace("<h3>", "<h2>").replace("</h3>", "</h2>")
                back = entry_backlink_block(meta["id"], backlinks.get(meta["id"]), lang)
                body = ('<main class="s-main"><div class="s-kicker">%s · %s</div><h1 class="s-title">%s</h1>'
                        '<p class="s-lede">%s</p><section class="s-note">%s</section>%s'
                        '<p class="s-note"><a href="%s">%s</a></p></main>'
                        % (AI_KICKER[0 if lang == "zh" else 1],
                           K.esc({"methods": "方法", "essays": "随笔", "stories": "故事",
                                  "compare": "比较", "provenance": "来源记录"}[section] if lang == "zh"
                                 else {"methods": "Method", "essays": "Essay", "stories": "Story",
                                       "compare": "Comparison", "provenance": "Provenance"}[section]),
                           K.esc(ai_title(meta, lang)), K.esc(ai_dek(meta, lang)),
                           body_html, back,
                           K.esc(K.lang_path("/%s/" % section, lang)),
                           "返回%s" % ("方法" if section == "methods" else "随笔" if section == "essays" else
                                      "故事" if section == "stories" else "比较" if section == "compare" else "来源记录") if lang == "zh"
                           else "Back to %s" % section))
                files[K.lang_path(path, lang).lstrip("/")] = K.page(
                    "ai", lang, path, ai_title(meta, lang), ai_dek(meta, lang), body)

    # Course lesson pages (/course/<id>.html): goals / body / practice /
    # self-check / prev-next / related entries, plus the entry backlink block.
    for it in lessons:
        meta = it["meta"]
        stage_obj = meta.get("stage_obj")
        stage_n = meta.get("stage")
        lesson_id = meta["id"]
        path = "/course/%s.html" % lesson_id
        paths.append(path)
        for lang in ("zh", "en"):
            body_text = K.lang_section(it["body"], lang)
            html_body = K.md_to_html(body_text)
            html_body = html_body.replace("<h3>", "<h2>").replace("</h3>", "</h2>")
            hero = ai_kb_hero(meta, lang)
            kicker = "%s · %s" % (AI_COURSE_KICKER if lang == "zh" else AI_COURSE_KICKER_EN,
                                  K.esc(K.pick(stage_obj or {}, "title", lang, "第 %s 阶段" % stage_n if lang == "zh" else "Stage %s" % stage_n)))
            goals = course_objective_block(meta, lang)
            practice = course_practice_block(meta, lang)
            check = course_checklist_block(meta, lang)
            prev_l, next_l = course_nav_links(lessons, meta)
            nav_links = []
            if prev_l:
                nav_links.append('<a class="course-nav" href="%s">← %s</a>'
                                 % (K.esc(course_lesson_href(prev_l["meta"], lang)), K.esc(ai_title(prev_l["meta"], lang))))
            if next_l:
                nav_links.append('<a class="course-nav" href="%s">%s →</a>'
                                 % (K.esc(course_lesson_href(next_l["meta"], lang)), K.esc(ai_title(next_l["meta"], lang))))
            nav = '<div class="course-nav">%s</div>' % "".join(nav_links) if nav_links else ""
            refs = course_list_block("关联词条", "Related entries", meta.get("entries") or [], lang, ref_index)
            prereq = course_list_block("先修", "Prerequisites", meta.get("prereq") or [], lang, ref_index)
            body = ('<main class="s-main k-article lesson-page">'
                    '<div class="s-kicker">%s</div><h1 class="s-title">%s</h1>'
                    '<p class="k-dek">%s</p>%s%s'
                    '<div class="k-body">%s</div>'
                    '%s%s'
                    '<p class="s-note"><a href="%s">%s</a></p></main>'
                    % (kicker, K.esc(ai_title(meta, lang)), K.esc(ai_dek(meta, lang)), hero, goals,
                       html_body, practice, check,
                       K.esc(K.lang_path("/course/", lang)),
                       "返回课程" if lang == "zh" else "Back to course"))
            body = body.replace("</main>", nav + refs + prereq + "</main>")
            files[K.lang_path(path, lang).lstrip("/")] = K.page(
                "ai", lang, path, ai_title(meta, lang), ai_dek(meta, lang), body,
                image=meta.get("image", ""))

    # Knowledge-base / method-section article pages: entry backlink block.
    for sec in AI_ENTRY_SECTIONS:
        zh, en = AI_KB[sec]
        for it in kb[sec]:
            meta = it["meta"]
            path = "/%s/%s.html" % (sec, meta["id"])
            paths.append(path)
            for lang in ("zh", "en"):
                body_text = K.lang_section(it["body"], lang)
                html_body = K.md_to_html(body_text)
                if lang == "en" and not html_body.strip():
                    html_body = "<p>This page is being translated. The Chinese original is available at the Chinese URL.</p>"
                # Knowledge pages are written with ### section headings; the
                # page title is an h1, so ### must become h2 to avoid a
                # h1->h3 jump (audit P1-5, 310 pages on ai).
                html_body = html_body.replace("<h3>", "<h2>").replace("</h3>", "</h2>")
                hero = ai_kb_hero(meta, lang)
                back = entry_backlink_block(meta["id"], backlinks.get(meta["id"]), lang)
                body = ('<main class="s-main k-article">'
                        '<div class="s-kicker">%s · %s</div><h1 class="s-title">%s</h1>'
                        '<p class="k-dek">%s</p>%s'
                        '<div class="k-body">%s</div>%s'
                        '<p class="s-note"><a href="%s">%s</a></p></main>'
                        % (AI_KB_KICKER if lang == "zh" else AI_KB_KICKER_EN,
                           K.esc(zh if lang == "zh" else en), K.esc(ai_title(meta, lang)),
                           K.esc(ai_dek(meta, lang)), hero, html_body, back,
                           K.esc(K.lang_path("/%s/" % sec, lang)),
                           "返回%s" % (zh if lang == "zh" else en) if lang == "zh" else "Back to %s" % en))
                files[K.lang_path(path, lang).lstrip("/")] = K.page(
                    "ai", lang, path, ai_title(meta, lang), ai_dek(meta, lang), body,
                    image=meta.get("image", ""))

    # Learning-path pages (/learn/<id>.html): ordered lesson list from the
    # route's `lessons` frontmatter field.
    for it in kb.get("learn") or []:
        meta = it["meta"]
        path = "/learn/%s.html" % meta["id"]
        paths.append(path)
        for lang in ("zh", "en"):
            html_body = K.md_to_html(K.lang_section(it["body"], lang))
            html_body = html_body.replace("<h3>", "<h2>").replace("</h3>", "</h2>")
            hero = ai_kb_hero(meta, lang)
            order = []
            for ref in meta.get("lessons") or []:
                target = next((x for x in lessons if x["meta"]["id"] == ref), None)
                if target is None:
                    continue
                order.append('<li class="route-lesson">%s</li>' % course_lesson_link(target, lang))
            order_block = ""
            if order:
                order_block = '<div class="route-order"><h2>%s</h2><ol>%s</ol></div>' % (
                    K.esc("这条路线学这些课" if lang == "zh" else "Lessons on this route"), "".join(order))
            body = ('<main class="s-main k-article">'
                    '<div class="s-kicker">%s · %s</div><h1 class="s-title">%s</h1>'
                    '<p class="k-dek">%s</p>%s'
                    '<div class="k-body">%s</div>%s'
                    '<p class="s-note"><a href="%s">%s</a></p></main>'
                    % (AI_LEARN_KICKER if lang == "zh" else AI_LEARN_KICKER_EN,
                       K.esc(AI_KB["learn"][0 if lang == "zh" else 1]), K.esc(ai_title(meta, lang)),
                       K.esc(ai_dek(meta, lang)), hero, html_body, order_block,
                       K.esc(K.lang_path("/learn/", lang)),
                       "返回入门路径" if lang == "zh" else "Back to learning paths"))
            files[K.lang_path(path, lang).lstrip("/")] = K.page(
                "ai", lang, path, ai_title(meta, lang), ai_dek(meta, lang), body,
                image=meta.get("image", ""))

    for it in recipes:
        meta = it["meta"]
        path = "/recipes/%s.html" % meta["id"]
        paths.append(path)
        iid = meta.get("image_id") or meta["id"]
        image = "/assets/img/%s.jpg" % iid
        for lang in ("zh", "en"):
            rows = ai_meta_rows(meta, lang)
            body = ('<main class="s-main"><div class="s-kicker">%s · %s</div><h1 class="s-title">%s</h1>'
                    '<p class="s-lede">%s</p>'
                    '<figure style="margin:0 0 24px"><img src="%s" alt="%s" loading="lazy" decoding="async" '
                    'style="width:100%%;max-height:520px;object-fit:cover;border-radius:10px">'
                    '<figcaption class="s-note">%s</figcaption></figure>'
                    '<section class="s-note">%s</section>'
                    '<section class="s-note">%s</section>'
                    '<section class="s-note">%s</section>'
                    '<p class="s-note"><a href="%s">%s</a> · <a href="%s">%s</a></p></main>'
                    % (AI_KICKER[0 if lang == "zh" else 1], "配方" if lang == "zh" else "Recipe",
                       K.esc(ai_title(meta, lang)), K.esc(ai_lede(it, lang)),
                       K.esc(image), K.esc(ai_title(meta, lang)),
                       K.esc("生成图；不是历史照片。" if lang == "zh" else "Generated image; not a historical photograph."),
                       rows, ai_prompt_block(meta, lang), K.md_to_html(K.lang_section(it["body"], lang)),
                       K.esc(ai_image_href({"id": iid}, lang)),
                       "查看影像记录" if lang == "zh" else "View image record",
                       K.esc(K.lang_path("/recipes/", lang)), "全部配方" if lang == "zh" else "All recipes"))
            files[K.lang_path(path, lang).lstrip("/")] = K.page(
                "ai", lang, path, ai_title(meta, lang), ai_lede(it, lang), body, image=image)

    return finish_site("ai", files, paths)


def build_aiera_site():
    images = ai_sorted(ai_load("images"), "images")
    series = ai_load("series")
    files = {}
    paths = ["/", "/records/", "/series/"]

    def image_cards(lang):
        return "".join(
            ai_card(ai_image_href(it["meta"], lang), ai_title(it["meta"], lang),
                    "%s · %s" % (it["meta"].get("year", ""), it["meta"].get("model", "")),
                    it["meta"].get("image", ""),
                    alt=K.pick(it["meta"], "alt", lang, "") or ai_title(it["meta"], lang))
            for it in images)

    for lang in ("zh", "en"):
        title = "AI 影像库" if lang == "zh" else "AI Image Archive"
        desc = ("AI 生成图像的记录、提示词与配方；与历史照片严格分开。"
                if lang == "zh" else
                "Records, prompts and recipes for AI-generated images, kept strictly apart from historical photographs.")
        count = "%d 条记录 · %d 个系列" % (len(images), len(series)) if lang == "zh" else "%d records · %d series" % (len(images), len(series))
        series_cards = "".join(ai_card(ai_series_href(it["meta"], lang), ai_title(it["meta"], lang),
                                       ai_dek(it["meta"], lang),
                                       "/assets/img/%s.jpg" % it["meta"]["cover"] if it["meta"].get("cover") else "",
                                       alt=ai_title(it["meta"], lang))
                               for it in series)
        body = ('<main class="s-main"><div class="s-kicker">%s</div><h1 class="s-title">%s</h1>'
                '<p class="s-lede">%s</p><p class="s-note">%s</p>'
                '<h2>%s</h2><div class="s-grid">%s</div>'
                '<h2>%s</h2><div class="s-grid">%s</div>'
                '<p class="s-note"><a href="https://ai.chenhua.net/%s">%s</a></p></main>'
                % (AI_ARCHIVE_KICKER[0 if lang == "zh" else 1], K.esc(title), K.esc(count),
                   K.esc("本库只收 AI 生成图像。每张图都有模型、日期、提示词、负向提示词与许可；不进入摄影史或绘画史序列。" if lang == "zh"
                         else "This archive holds AI-generated images only. Each image names its model, date, prompt, negative prompt and licence; none enters the photography or painting history sequences."),
                   "系列" if lang == "zh" else "Series", series_cards,
                   "全部记录" if lang == "zh" else "All records", image_cards(lang),
                   "en/" if lang == "en" else "",
                   "阅读方法与声明" if lang == "zh" else "Read methods and disclosure"))
        files[K.lang_path("/", lang).lstrip("/") + "index.html"] = K.page("aiera", lang, "/", title, desc, body)

        records_body = ('<main class="s-main"><div class="s-kicker">%s</div><h1 class="s-title">%s</h1>'
                        '<p class="s-lede">%s</p><div class="s-grid">%s</div></main>'
                        % ("完整目录" if lang == "zh" else "Full catalogue",
                           K.esc(("AI 影像库目录" if lang == "zh" else "AI image archive catalogue")),
                           K.esc(count), image_cards(lang)))
        files[K.lang_path("/records/", lang).lstrip("/") + "index.html"] = K.page(
            "aiera", lang, "/records/", "%s · %s" % (title, "目录" if lang == "zh" else "catalogue"),
            "%s · %s" % (title, "目录" if lang == "zh" else "catalogue"), records_body)

        series_body = ('<main class="s-main"><div class="s-kicker">%s</div><h1 class="s-title">%s</h1>'
                       '<p class="s-lede">%s</p><div class="s-grid">%s</div></main>'
                       % ("系列" if lang == "zh" else "Series", K.esc("系列" if lang == "zh" else "Series"),
                          K.esc("%d 个系列" % len(series) if lang == "zh" else "%d series" % len(series)),
                          series_cards))
        files[K.lang_path("/series/", lang).lstrip("/") + "index.html"] = K.page(
            "aiera", lang, "/series/", "%s · %s" % (title, "系列" if lang == "zh" else "series"),
            "%s · %s" % (title, "系列" if lang == "zh" else "series"), series_body)

    for it in series:
        meta = it["meta"]
        path = "/series/%s.html" % meta["id"]
        paths.append(path)
        members = [x for x in images if x["meta"].get("series") == meta["id"]]
        for lang in ("zh", "en"):
            cover = ""
            if members:
                cover = ('<figure style="margin:0 0 24px"><img src="%s" alt="%s" loading="lazy" decoding="async" '
                         'style="width:100%%;max-height:480px;object-fit:cover;border-radius:10px"></figure>'
                         % (K.esc(members[0]["meta"].get("image", "")),
                            K.esc(K.pick(members[0]["meta"], "alt", lang, ""))))
            cards = "".join(ai_card(ai_image_href(x["meta"], lang), ai_title(x["meta"], lang),
                                    "%s · %s" % (x["meta"].get("year", ""), x["meta"].get("model", "")),
                                    x["meta"].get("image", ""),
                                    alt=K.pick(x["meta"], "alt", lang, "") or ai_title(x["meta"], lang))
                            for x in members)
            body = ('<main class="s-main"><div class="s-kicker">%s</div><h1 class="s-title">%s</h1>'
                    '<p class="s-lede">%s</p>%s<section class="s-note">%s</section>'
                    '<h2>%s</h2><div class="s-grid">%s</div>'
                    '<p class="s-note"><a href="%s">%s</a></p></main>'
                    % (AI_ARCHIVE_KICKER[0 if lang == "zh" else 1], K.esc(ai_title(meta, lang)),
                       K.esc(ai_dek(meta, lang)), cover,
                       K.md_to_html(K.lang_section(it["body"], lang)),
                       "系列中的记录" if lang == "zh" else "Records in this series", cards,
                       K.esc(K.lang_path("/series/", lang)), "全部系列" if lang == "zh" else "All series"))
            files[K.lang_path(path, lang).lstrip("/")] = K.page(
                "aiera", lang, path, ai_title(meta, lang), ai_dek(meta, lang), body)

    for it in images:
        meta = it["meta"]
        path = "/image/%s.html" % meta["id"]
        paths.append(path)
        series_id = meta.get("series", "")
        for lang in ("zh", "en"):
            series_names = {s["meta"]["id"]: ai_title(s["meta"], lang) for s in series}
            body = ('<main class="s-main"><div class="s-kicker">%s · %s</div><h1 class="s-title">%s</h1>'
                    '<p class="s-lede">%s</p>'
                    '<figure style="margin:0 0 24px"><img src="%s" alt="%s" loading="lazy" decoding="async" '
                    'width="1373" height="1717" style="width:auto;max-width:100%%;max-height:calc(100vh - 150px);display:block;margin:0 auto;border-radius:10px">'
                    '<figcaption class="s-note">%s</figcaption></figure>'
                    '<section class="s-note">%s</section>'
                    '<section class="s-note">%s</section>'
                    '<section class="s-note">%s</section>'
                    '<p class="s-note"><a href="%s">%s</a> · <a href="%s">%s</a> · <a href="%s">%s</a></p></main>'
                    % (AI_ARCHIVE_KICKER[0 if lang == "zh" else 1], "记录" if lang == "zh" else "Record",
                       K.esc(ai_title(meta, lang)), K.esc(ai_lede(it, lang)),
                       K.esc(meta.get("image", "")), K.esc(K.pick(meta, "alt", lang, "")),
                       K.esc(K.pick(meta, "disclosure", lang, "")),
                       ai_meta_rows(meta, lang, series_names),
                       K.md_to_html(K.lang_section(it["body"], lang)),
                       ai_prompt_block(meta, lang),
                       K.esc(ai_series_href({"id": series_id}, lang)) if series_id else K.esc(K.lang_path("/series/", lang)),
                       "所属系列" if lang == "zh" else "Series",
                       K.esc(K.page_url("ai", "/recipes/%s.html" % (meta.get("recipe") or meta["id"]), lang)),
                       "完整配方" if lang == "zh" else "Full recipe",
                       K.esc(K.lang_path("/records/", lang)), "全部记录" if lang == "zh" else "All records"))
            files[K.lang_path(path, lang).lstrip("/")] = K.page(
                "aiera", lang, path, ai_title(meta, lang), ai_lede(it, lang), body,
                extra_head=ai_image_jsonld(meta, lang, path), image=meta.get("image", ""))

    return finish_site("aiera", files, paths)



def record_meta_rows(rec, lang):
    m = rec["meta"]
    rows = []
    def add(label_zh, label_en, value):
        if value in (None, "", []):
            return
        rows.append((label_zh, label_en, value))
    if lang == "en":
        add("作者", "Creator", meta_en(m, "creator"))
        add("流派", "Movement", meta_en(m, "movement"))
        add("馆藏", "Collection", meta_en(m, "holding"))
        add("尺寸", "Dimensions", meta_en(m, "dimensions"))
        add("材质", "Medium", meta_en(m, "medium"))
        add("来源", "Source", meta_en(m, "source_short"))
        add("年代", "Date", m.get("date_label_en") or (str(year_of(m)) if year_of(m) else ""))
        add("地域", "Region", meta_en(m, "region"))
        add("许可", "Licence", meta_en(m, "license"))
        add("权利状态", "Rights", meta_en(m, "rights_status"))
    else:
        add("作者", "Creator", K.pick(m, "creator", lang))
        add("流派", "Movement", K.pick(m, "movement", lang))
        add("馆藏", "Collection", K.pick(m, "holding", lang))
        add("尺寸", "Dimensions", K.pick(m, "dimensions", lang))
        add("材质", "Medium", K.pick(m, "medium", lang))
        add("来源", "Source", K.pick(m, "source_short", lang) or m.get("source"))
        add("年代", "Date", K.pick(m, "date_label", lang) or year_of(m))
        add("地域", "Region", K.pick(m, "region", lang))
        add("许可", "Licence", m.get("license"))
        add("权利状态", "Rights", RIGHTS_ZH_NOTE.get(str(m.get("rights_status")), m.get("rights_status")))
    return rows


# rights_status 枚举的中文解释性标注（合规清单 P1：NKCR 需标注"来源声明、非许可"）
RIGHTS_ZH_NOTE = {
    "NKCR": "NKCR（来源声明，非许可）",
}


def date_en(meta):
    """Render a catalogue date in English without Chinese labels."""
    explicit = meta.get("date_label_en")
    if explicit:
        return str(explicit)
    label = str(meta.get("date_label") or "")
    if not label:
        return str(year_of(meta) or "")
    if not re.search(r"[\u4e00-\u9fff]", label):
        return label
    m = re.match(r"^约\s*(\d{3,4})\s*[–-]\s*(\d{3,4})$", label)
    if m:
        return "c. %s–%s" % m.groups()
    m = re.match(r"^约\s*(\d{3,4})$", label)
    if m:
        return "c. " + m.group(1)
    months = ["", "January", "February", "March", "April", "May", "June",
              "July", "August", "September", "October", "November", "December"]
    m = re.match(r"^公元前\s*(\d+)\s*年(?:\s*(\d+)\s*月)?(?:\s*(\d+)\s*日)?$", label)
    if m:
        y, mo, d = m.groups()
        out = "%s BCE" % y
        if mo and 1 <= int(mo) <= 12:
            out += ", %s" % months[int(mo)]
        if d:
            out += " %s" % d
        return out
    m = re.match(r"^公元\s*(\d+)\s*年(?:\s*(\d+)\s*月)?(?:\s*(\d+)\s*日)?$", label)
    if m:
        y, mo, d = m.groups()
        out = y
        if mo and 1 <= int(mo) <= 12:
            out += ", %s" % months[int(mo)]
        if d:
            out += " %s" % d
        return out
    return re.sub(r"约\s*", "c. ", label)


def record_page(rec, lang, all_records):
    meta = rec["meta"]
    century = century_of(meta)
    site_key = "photo" if rec["collection"] == "links" else century
    path = record_path(rec)
    title = record_title(meta, lang)
    title_en = clean_title(meta.get("title_en") or title)
    if lang == "en":
        desc = " · ".join(str(x) for x in [str(year_of(meta) or ""), meta_en(meta, "creator")] if x)
    else:
        desc = K.pick(meta, "date_label", lang) + " · " + K.pick(meta, "creator", lang)
    image, thumb = image_url(rec, century)
    body_text = re.sub(r"!\[.*?\]\([^)]*\)\s*", "", rec["body"], flags=re.S).strip()
    note = body_text if lang == "zh" else ""
    if lang == "en":
        title = record_title(meta, lang)
        note = record_note(meta, lang)
    if note:
        note_html = K.md_to_html(note)
    elif lang == "en":
        note_html = "<p>%s</p>" % K.esc("An English catalogue note for this record is not available; the object metadata below is authoritative.")
    else:
        note_html = ""
    fig = ""
    if image:
        fig = ('<figure class="s-figure"><a href="%s" target="_blank" rel="noopener">'
               '<img src="%s" alt="%s" fetchpriority="high" decoding="async"></a>'
               '<figcaption>%s</figcaption></figure>'
               % (K.esc(image), K.esc(thumb or image), K.esc(title),
                  K.esc(" · ".join(str(x) for x in [meta_en(meta, "creator") if lang == "en" else K.pick(meta, "creator", lang),
                                                     meta_en(meta, "source_short") if lang == "en" else K.pick(meta, "source_short", lang),
                                                     meta_en(meta, "license") if lang == "en" else meta.get("license")] if x))))
    elif IMAGES.get(meta["id"]) or meta.get("image") or meta.get("source_image"):
        fig = '<p class="s-dek">%s</p>' % K.esc(
            "Image withheld for licensing or compliance reasons; source and licence details are below."
            if lang == "en" else "图片因授权或合规限制未展示；来源与许可信息见下方。")
    rows = "".join("<div><b>%s</b>%s</div>" % (K.esc(z if lang == "zh" else e), K.esc(v)) for z, e, v in record_meta_rows(rec, lang))
    actions = []
    if meta.get("page_url"):
        actions.append('<a class="s-btn" href="%s" target="_blank" rel="noopener">%s</a>' % (
            K.esc(meta["page_url"]), "Object page ↗" if lang == "en" else "对象页 ↗"))
    if meta.get("license_url"):
        actions.append('<a class="s-btn" href="%s" target="_blank" rel="noopener">%s</a>' % (
            K.esc(meta["license_url"]), "Licence deed ↗" if lang == "en" else "许可原文 ↗"))
    if meta.get("source_url") and meta.get("source_url") != meta.get("page_url"):
        actions.append('<a class="s-btn" href="%s" target="_blank" rel="noopener">%s</a>' % (
            K.esc(meta["source_url"]), "Source ↗" if lang == "en" else "来源 ↗"))
    actions.append('<a class="s-btn gold" href="%s">%s</a>' % (
        K.esc(K.origin(site_key) + K.lang_path("/records/" if rec["collection"] != "links" else "/", lang)),
        "Back to the century" if lang == "en" else "返回本世纪"))
    related = [r for r in all_records if r is not rec and r["collection"] == rec["collection"] and century_of(r["meta"]) == century][:4]
    related_html = ""
    if related:
        related_html = ('<section class="s-related"><h2>%s</h2><div class="s-grid">%s</div></section>'
                        % ("同世纪记录" if lang == "zh" else "More from this century",
                           "".join(card_html(r, lang, site_key) for r in related)))
    ld = {
        "@context": "https://schema.org",
        "@type": "VisualArtwork" if rec["collection"] == "paintings" else ("Photograph" if rec["collection"] == "photos" else "CreativeWork"),
        "name": title_en if lang == "en" else title,
        "alternateName": title if lang == "en" else title_en,
        "datePublished": date_en(meta) if lang == "en" else str(meta.get("date_label") or year_of(meta) or ""),
        "creator": meta_en(meta, "creator") if lang == "en" else K.pick(meta, "creator", "zh"),
        "creditText": " · ".join(str(x) for x in [
            meta_en(meta, "creator") if lang == "en" else K.pick(meta, "creator", "zh"),
            meta_en(meta, "source_short") if lang == "en" else K.pick(meta, "source_short", "zh"),
            meta_en(meta, "license") if lang == "en" else meta.get("license")] if x),
        "license": meta.get("license_url") or meta.get("license"),
        "isPartOf": K.origin(site_key) + "/",
        "inLanguage": ["zh-CN", "en"],
    }
    if image:
        ld["contentUrl"] = image
        ld["thumbnailUrl"] = thumb or image
    extra = '<script type="application/ld+json">%s</script>\n' % json.dumps(ld, ensure_ascii=False)
    kicker = {"paintings": ("绘画记录", "Painting record"), "photos": ("照片记录", "Photograph record"),
              "objects": ("器物记录", "Object record"), "links": ("外链卡", "External link card")}[rec["collection"]]
    body = ('<main class="s-main"><div class="s-kicker">%s · %s</div>'
            '<h1 class="s-title">%s</h1>'
            '<div class="s-sub"><span>%s</span></div>%s'
            '<div class="s-note">%s</div>'
            '<div class="s-meta">%s</div>'
            '<div class="s-actions">%s</div>%s</main>'
            % (kicker[0] if lang == "zh" else kicker[1], K.esc(date_en(meta) if lang == "en" else (meta.get("date_label") or year_of(meta) or "")),
               K.esc(title),
               K.esc(" · ".join(str(x) for x in [
                   (meta_en(meta, "region") if lang == "en" else K.pick(meta, "place", lang)),
                   (meta_en(meta, "medium") if lang == "en" else K.pick(meta, "medium", lang))] if x)),
               fig, note_html, rows, "".join(actions), related_html))
    return K.page(site_key, lang, path, title, desc, body, extra, "article", image)


def build_records(records):
    global EN_RECORDS
    EN_RECORDS = K.load_en_records(PAINT, PHOTO)
    counts = {}
    by_site = {s: [] for s in RECORD_SITES}
    for rec in records:
        if rec["collection"] in ("links", "stories"):
            continue
        rec["_century"] = century_of(rec["meta"])
        if rec["_century"] in by_site:
            by_site[rec["_century"]].append(rec)
    for site_key, items in by_site.items():
        files = {}
        paths = ["/", "/records/"]
        items.sort(key=lambda r: (year_of(r["meta"]) or 0, r["meta"]["id"]))
        page_size = 60
        page_count = max(1, (len(items) + page_size - 1) // page_size)
        for lang in ("zh", "en"):
            title = SITE_TITLES.get(site_key, (K.site_meta(site_key)["zh"], K.site_meta(site_key)["en"]))[0 if lang == "zh" else 1]
            desc = ("%s 世纪的绘画、照片与器物记录" if lang == "zh" else "Painting, photograph and object records of the %s century") % site_key.replace("century", "")
            # The century landing page is a curated entry point, not a dump of
            # every record. Keep it small and point readers to the paginated
            # catalogue; this also keeps the four large century sites fast.
            latest = list(reversed(items))[:36]
            cards = "".join(card_html(r, lang, site_key) for r in latest)
            body = ('<main class="s-main"><div class="s-kicker">%s</div>'
                    '<h1 class="s-title">%s</h1><p class="s-lede">%s</p>'
                    '<p class="s-note">%s</p>'
                    '<h2>%s</h2><div class="s-grid">%s</div>'
                    '<p class="s-note"><a class="s-btn" href="%s">%s</a></p></main>'
                    % ("记录层" if lang == "zh" else "Record layer", K.esc(title),
                       K.esc("%d 条记录 · 最近入藏" % len(items) if lang == "zh" else "%d records · recently added" % len(items)),
                       K.esc("本页只展示最近 36 条；完整目录按 60 条一页分页，避免一次加载数千张图。" if lang == "zh"
                             else "This page shows the latest 36 records only; the full catalogue is paginated at 60 records per page instead of loading thousands of images at once."),
                       "最近记录" if lang == "zh" else "Recent records", cards,
                       K.esc(K.lang_path("/records/", lang)),
                       "进入完整目录（%d 页）" % page_count if lang == "zh" else "Open the full catalogue (%d pages)" % page_count))
            files[K.lang_path("/", lang).lstrip("/") + "index.html"] = K.page(site_key, lang, "/", title, desc, body)

            # Paginated catalogue. Page 1 keeps the historical /records/ URL;
            # later pages live at /records/p2/, /records/p3/ ...
            for page in range(page_count):
                chunk = items[page * page_size:(page + 1) * page_size]
                if page == 0:
                    path = "/records/"
                else:
                    path = "/records/p%d/" % (page + 1)
                    if path not in paths:
                        paths.append(path)
                page_cards = "".join(card_html(r, lang, site_key) for r in chunk)
                nav = []
                if page > 0:
                    prev_path = "/records/" if page == 1 else "/records/p%d/" % page
                    nav.append('<a class="s-btn" href="%s">%s</a>' % (
                        K.esc(K.lang_path(prev_path, lang)), "上一页" if lang == "zh" else "Previous"))
                nav.append('<span class="s-note">%s</span>' % K.esc(
                    "%d / %d" % (page + 1, page_count)))
                if page + 1 < page_count:
                    nav.append('<a class="s-btn" href="%s">%s</a>' % (
                        K.esc(K.lang_path("/records/p%d/" % (page + 2), lang)), "下一页" if lang == "zh" else "Next"))
                body = ('<main class="s-main"><div class="s-kicker">%s</div>'
                        '<h1 class="s-title">%s</h1><p class="s-lede">%s</p>'
                        '<div class="s-grid">%s</div>'
                        '<div class="s-actions" style="margin-top:24px;display:flex;gap:12px;align-items:center;flex-wrap:wrap">%s</div>'
                        '<p class="s-note"><a href="%s">%s</a></p></main>'
                        % ("完整目录" if lang == "zh" else "Full catalogue",
                           K.esc(title + ("目录" if lang == "zh" else " catalogue")),
                           K.esc("第 %d / %d 页 · 每页 60 条" % (page + 1, page_count) if lang == "zh"
                                 else "Page %d of %d · 60 records per page" % (page + 1, page_count)),
                           page_cards, "".join(nav),
                           K.esc(K.lang_path("/", lang)), "返回本世纪" if lang == "zh" else "Back to the century"))
                files[K.lang_path(path, lang).lstrip("/") + ("index.html" if path.endswith("/") else "")] = K.page(
                    site_key, lang, path, title + ("目录" if lang == "zh" else " catalogue"), desc, body)
        for r in items:
            for lang in ("zh", "en"):
                path = record_path(r)
                files[K.lang_path(path, lang).lstrip("/")] = record_page(r, lang, items)
                if path not in paths:
                    paths.append(path)
        counts[site_key] = finish_site(site_key, files, paths)
    return counts, by_site


def collection_pages(repo, site_key, section, types, lang_title):
    """Build index + article pages for history/ or craft/ collections.

    Hero/works image references resolve through the globally loaded
    RECORD_INDEX (populated by main() before any content site is built).
    """
    out = []
    for type_key in types:
        d = repo / section / type_key
        if not d.exists():
            continue
        for p in sorted(d.glob("*.md")):
            meta, body = K.read_md(p)
            meta.setdefault("id", p.stem)
            out.append({"type": type_key, "meta": meta, "body": body, "path": p})
    return out


def first_para(body, lang):
    text = K.lang_section(body, lang)
    for line in text.splitlines():
        s = line.strip()
        if s and not s.startswith("#") and not s.startswith("**") and s != "---":
            return s
    return ""


def item_title(meta, lang):
    for key in ("title_" + lang, "name_" + lang, "zh" if lang == "zh" else "en", "title", "name"):
        if meta.get(key):
            return str(meta[key])
    return meta.get("id", "")


SOURCE_HOSTS = {
    "clevelandart.org": "Cleveland Museum of Art · object page",
    "metmuseum.org": "The Metropolitan Museum of Art · object page",
    "commons.wikimedia.org": "Wikimedia Commons · file page",
    "upload.wikimedia.org": "Wikimedia Commons · file",
    "getty.edu": "Getty Conservation Institute",
    "nasa.gov": "NASA",
    "loc.gov": "Library of Congress",
    "si.edu": "Smithsonian Institution",
    "rijksmuseum.nl": "Rijksmuseum",
    "artic.edu": "Art Institute of Chicago",
    "moma.org": "Museum of Modern Art, New York",
    "nga.gov": "National Gallery of Art, Washington",
    "guggenheim.org": "Solomon R. Guggenheim Museum",
    "tate.org.uk": "Tate",
    "britishmuseum.org": "The British Museum",
    "dpm.org.cn": "The Palace Museum",
    "wikipedia.org": "Wikipedia",
}


def source_label(source, lang):
    label = source.get("title_" + lang) or source.get("title") or source.get("url") or ""
    if lang != "en" or not re.search(r"[\u4e00-\u9fff]", label):
        return label
    host = urlparse(source.get("url") or "").netloc.lower().replace("www.", "")
    for suffix, name in SOURCE_HOSTS.items():
        if host == suffix or host.endswith("." + suffix):
            return name
    return (host + " · source") if host else "Source"


def item_years(meta, lang):
    value = meta.get("years_" + lang) or meta.get("years") or meta.get("date_label") or meta.get("date") or ""
    # English pages render 「约」 as 「c.」 (audit P2-4, 8 artist pages).
    if lang == "en":
        value = re.sub(r"约\s*", "c. ", str(value))
    return value


EN_LABELS = {
    "问题": "Question", "论点": "Thesis", "观看": "Look", "说明": "Note",
    "摘要": "Summary", "特征": "Traits", "小传": "Biography", "导言": "Introduction",
    "结语": "Closing", "背景": "Context", "为什么": "Why", "解读": "Reading",
    "关键词": "Keywords", "主题": "Themes", "步骤": "Steps", "副题": "Subtitle",
    "路线": "Route", "名称": "Name",
}


RECORD_INDEX = {}


def figure_html(fig, lang):
    fig_id = str(fig.get("id") or "")
    kind = fig.get("kind") or "record"
    if kind == "diagram":
        src = fig.get("src") or ""
        caption = fig.get("caption_" + lang) or fig.get("caption_zh") or ""
        tag = "示意图" if lang == "zh" else "Diagram"
        for sep in ("：", ": "):
            if caption.startswith(tag + sep):
                caption = caption[len(tag) + len(sep):].lstrip()
                break
        return ('<figure class="k-figure k-diagram" id="fig-%s"><img src="%s" alt="%s" loading="lazy" decoding="async">'
                '<figcaption><span class="k-diagram-tag">%s</span> %s</figcaption></figure>'
                % (K.esc(fig_id), K.esc(src), K.esc(caption), tag, K.esc(caption)))
    rec = RECORD_INDEX.get(str(fig.get("record") or ""))
    if not rec:
        return ""
    image, thumb = image_url(rec, century_of(rec["meta"]))
    if not image:
        return ""
    caption = clean_caption(fig.get("caption_" + lang) or fig.get("caption_zh") or "")
    if lang == "en" and (not caption or re.search(r"[\u4e00-\u9fff]", caption)):
        cap_title = record_title(rec["meta"], "en")
        cap_creator = meta_en(rec["meta"], "creator")
        caption = ("%s, %s" % (cap_creator, cap_title)) if cap_creator else cap_title
    credit = clean_caption(fig.get("credit_" + lang) or fig.get("credit") or "")
    if lang == "en" and rec and (not credit or re.search(r"[\u4e00-\u9fff]", credit)):
        credit = rec["meta"].get("image_credit_en") or " · ".join(
            str(x) for x in [meta_en(rec["meta"], "source_short"), meta_en(rec["meta"], "license")] if x)
    record_url = K.origin(century_of(rec["meta"])) + K.lang_path(record_path(rec), lang)
    return ('<figure class="k-figure" id="fig-%s"><a href="%s"><img src="%s" alt="%s" loading="lazy" decoding="async"></a>'
            '<figcaption>%s%s<a class="k-record-link" href="%s">%s</a></figcaption></figure>'
            % (K.esc(fig_id), K.esc(image), K.esc(thumb or image), K.esc(caption), K.esc(caption),
               (" · " + K.esc(credit)) if credit else "", K.esc(record_url),
               "查看记录 ↗" if lang == "zh" else "Record ↗"))


def slugify(text):
    text = re.sub(r"<[^>]+>", "", str(text)).strip().lower()
    text = re.sub(r"[^\w\u4e00-\u9fff]+", "-", text)
    return text.strip("-")[:60] or "section"


def readings_title(meta, lang):
    """Readings pages have no title field; use the linked work's catalogue title.

    The md frontmatter carries only ``work: <record-id>``; the work record
    holds the human-readable title (title_zh / title_en / title). Fall back
    to the machine id when the work record cannot be resolved.
    """
    if meta.get("title") or meta.get("title_" + lang):
        return item_title(meta, lang)
    work = str(meta.get("work") or "").strip()
    if not work:
        return item_title(meta, lang)
    rec = RECORD_INDEX.get(work)
    if rec:
        title = clean_title(record_title(rec["meta"], lang))
        if title:
            return title
    return item_title(meta, lang)


def article_page_v33(site_key, lang, section, type_key, item, all_items):
    meta = item["meta"]
    title = readings_title(meta, lang)
    body_text = K.lang_section(item["body"], lang)
    figures = {str(f.get("id")): f for f in (meta.get("figures") or [])}

    def token_repl(match):
        return "@@FIG_%s@@" % match.group(1)

    body_text = re.sub(r"\{\{figure:([^}]+)\}\}", token_repl, body_text)
    html_body = K.md_to_html(body_text)
    for fid, fig in figures.items():
        html_body = html_body.replace("@@FIG_%s@@" % fid, figure_html(fig, lang))

    toc = []
    def h2_repl(match):
        tag = match.group(1)
        text = re.sub(r"<[^>]+>", "", match.group(2)).strip()
        anchor = slugify(text)
        toc.append((anchor, text))
        return '<h%s id="%s">%s</h%s>' % (tag, anchor, match.group(2), tag)
    html_body = re.sub(r"<h([23])>(.*?)</h\1>", h2_repl, html_body, flags=re.S)

    facts = meta.get("key_facts") or []
    facts_html = ""
    if facts:
        items = "".join(
            "<li>%s</li>" % K.esc(f.get(lang))
            for f in facts if isinstance(f, dict) and f.get(lang)
        )
        if items:
            facts_html = '<section class="k-facts"><h2>%s</h2><ul>%s</ul></section>' % (
                "关键事实" if lang == "zh" else "Key facts", items)

    toc_html = ""
    if toc:
        toc_html = '<nav class="k-toc" aria-label="%s"><b>%s</b><ol>%s</ol></nav>' % (
            "目录" if lang == "zh" else "Contents", "目录" if lang == "zh" else "Contents",
            "".join('<li><a href="#%s">%s</a></li>' % (K.esc(a), K.esc(t)) for a, t in toc))

    sources = meta.get("sources") or []
    sources_html = ""
    if sources:
        rows = []
        for s in sources:
            label = source_label(s, lang)
            url = s.get("url") or ""
            if url:
                rows.append('<li><a href="%s" rel="noopener" target="_blank">%s</a></li>' % (K.esc(url), K.esc(label)))
            else:
                rows.append('<li><span>%s</span></li>' % K.esc(label))
        sources_html = '<section class="k-sources"><h2>%s</h2><ol>%s</ol></section>' % (
            "来源" if lang == "zh" else "Sources", "".join(rows))

    related = meta.get("related") or []
    related_html = ""
    if related:
        content_titles = {str(it["meta"].get("id")): item_title(it["meta"], lang) for it in all_items}
        links = []
        for r in related:
            rid = r.get("id")
            rtype = r.get("type")
            if rtype == "record":
                rec = RECORD_INDEX.get(rid)
                if not rec:
                    continue
                href = K.origin(century_of(rec["meta"])) + K.lang_path(record_path(rec), lang)
                label = record_title(rec["meta"], lang)
            else:
                href = K.lang_path("/%s/%s/%s.html" % (section, rtype, rid), lang)
                label = content_titles.get(str(rid)) or r.get("title") or rid
            links.append('<a class="s-card" href="%s"><div class="c"><b>%s</b></div></a>' % (K.esc(href), K.esc(label)))
        if links:
            related_html = '<section class="k-related"><h2>%s</h2><div class="s-grid">%s</div></section>' % (
                "相关阅读" if lang == "zh" else "Related", "".join(links))

    path = "/%s/%s/%s.html" % (section, type_key, meta.get("id"))
    type_label = TYPE_LABELS.get(type_key, (type_key, type_key))[0 if lang == "zh" else 1]
    section_label = ("历史" if lang == "zh" else "History") if section == "history" else ("技艺" if lang == "zh" else "Craft")
    dek = meta.get("dek_" + lang) or meta.get("dek_zh") or ""
    hero = ""
    # Hero image: a record id resolved through the loaded records (the hero
    # field points at a catalogue work, e.g. caravaggio's painting). When the
    # record is not loaded (content-only build), fall back to the preview
    # image table so the figure still renders.
    hero_id = meta.get("hero")
    hero_rec = RECORD_INDEX.get(str(hero_id or ""))
    if hero_rec:
        hero = figure_html({"id": "hero", "record": hero_id,
                            "caption_zh": meta.get("hero_caption_zh", ""),
                            "caption_en": meta.get("hero_caption_en", ""),
                            "credit": meta.get("hero_credit_" + lang) or meta.get("hero_credit", "")}, lang)
    elif hero_id and hero_id in IMAGES:
        image, thumb = image_url({"meta": {"id": hero_id}})
        if image:
            caption = K.pick(meta, "hero_caption", lang, "") or K.pick(meta, "title", lang, "")
            credit = meta.get("hero_credit_" + lang) or meta.get("hero_credit") or ""
            hero = ('<figure class="k-figure" id="fig-hero"><img src="%s" alt="%s" loading="lazy" decoding="async">'
                    '<figcaption>%s%s</figcaption></figure>'
                    % (K.esc(thumb or image), K.esc(caption), K.esc(caption),
                       (" · " + K.esc(credit)) if credit else ""))
    body = ('<main class="s-main k-article">'
            '<div class="s-kicker">%s · %s</div><h1 class="s-title">%s</h1>'
            '<p class="k-dek">%s</p>%s'
            '<div class="k-layout">%s<div class="k-body">%s%s%s%s</div></div></main>'
            % (section_label, K.esc(type_label), K.esc(title), K.esc(dek), hero,
               toc_html, facts_html, html_body, sources_html, related_html))
    desc = meta.get("dek_" + lang) or meta.get("dek_zh") or first_para(item["body"], lang) or title
    return K.page(site_key, lang, path, title, desc, body, image=hero_image(meta, lang))


def hero_figure(meta, lang):
    """Resolve the md ``hero`` field (a record id) into a lead figure.

    The photography pipeline renders this in article_page_v33; the paint
    pipeline (no tier/figures) must also emit it, otherwise ~113 pages
    (artists/periods/regions/trails/movements/techniques) lose their lead
    image even though the md defines a hero record.
    """
    hero_id = meta.get("hero")
    hero_rec = RECORD_INDEX.get(str(hero_id or ""))
    if hero_rec:
        return figure_html({"id": "hero", "record": hero_id,
                            "caption_zh": meta.get("hero_caption_zh", ""),
                            "caption_en": meta.get("hero_caption_en", ""),
                            "credit": meta.get("hero_credit_" + lang) or meta.get("hero_credit", "")}, lang)
    if hero_id and hero_id in IMAGES:
        image, thumb = image_url({"meta": {"id": hero_id}})
        if image:
            caption = K.pick(meta, "hero_caption", lang, "") or K.pick(meta, "title", lang, "")
            credit = meta.get("hero_credit_" + lang) or meta.get("hero_credit") or ""
            return ('<figure class="k-figure" id="fig-hero"><img src="%s" alt="%s" loading="lazy" decoding="async">'
                    '<figcaption>%s%s</figcaption></figure>'
                    % (K.esc(thumb or image), K.esc(caption), K.esc(caption),
                       (" · " + K.esc(credit)) if credit else ""))
    return ""


def hero_image(meta, lang):
    """Absolute URL of the md ``hero`` record image, for og:image/twitter:card."""
    hero_id = meta.get("hero")
    rec = RECORD_INDEX.get(str(hero_id or ""))
    if rec:
        image, _thumb = image_url(rec)
        return image or ""
    if hero_id and hero_id in IMAGES:
        image, _thumb = image_url({"meta": {"id": hero_id}})
        return image or ""
    return ""


def article_page(site_key, lang, section, type_key, item, all_items):
    meta = item["meta"]
    if meta.get("tier") and meta.get("figures"):
        return article_page_v33(site_key, lang, section, type_key, item, all_items)
    title = readings_title(meta, lang)
    body_text = K.lang_section(item["body"], lang)
    if lang == "en":
        for zh, en in EN_LABELS.items():
            body_text = body_text.replace("**" + zh + "**", "**" + en + "**")
    html_body = K.md_to_html(body_text)
    if not html_body and lang == "en":
        html_body = "<p>This page is being translated. The Chinese original is available at the Chinese URL.</p>"
    path = "/%s/%s/%s.html" % (section, type_key, meta.get("id"))
    years = item_years(meta, lang)
    type_label = TYPE_LABELS.get(type_key, (type_key, type_key))[0 if lang == "zh" else 1]
    section_label = ("历史" if lang == "zh" else "History") if section == "history" else ("技艺" if lang == "zh" else "Craft")
    hero = hero_figure(meta, lang)
    # Content pages share the site representative image in og:image so social
    # cards get a preview (audit P2-2).
    og_image = hero_image(meta, lang)
    facts_html = ""
    facts = meta.get("key_facts") or []
    if facts:
        rows = "".join("<li>%s</li>" % K.esc(f.get(lang)) for f in facts
                       if isinstance(f, dict) and f.get(lang))
        if rows:
            facts_html = '<section class="k-facts"><h2>%s</h2><ul>%s</ul></section>' % (
                "关键事实" if lang == "zh" else "Key facts", rows)
    sources_html = ""
    sources = meta.get("sources") or []
    if sources:
        rows = []
        for s in sources:
            if not isinstance(s, dict):
                continue
            label = (s.get("title_" + lang) or s.get("title") or s.get("title_zh") or s.get("url") or "")
            if not label:
                continue
            url = s.get("url") or ""
            if url:
                rows.append('<li><a href="%s" rel="noopener" target="_blank">%s</a></li>' % (K.esc(url), K.esc(label)))
            else:
                rows.append('<li><span>%s</span></li>' % K.esc(label))
        if rows:
            sources_html = '<section class="k-sources"><h2>%s</h2><ol>%s</ol></section>' % (
                "来源" if lang == "zh" else "Sources", "".join(rows))
    related_html = ""
    related = meta.get("related") or []
    if related:
        title_map = {(it["type"], str(it["meta"].get("id"))): item_title(it["meta"], lang) for it in all_items}
        links = []
        for r in related:
            if not isinstance(r, dict):
                continue
            rid = str(r.get("id") or "")
            rtype = r.get("type")
            if not rid or not rtype:
                continue
            if (rtype, rid) not in title_map:
                continue
            href = K.lang_path("/%s/%s/%s.html" % (section, rtype, rid), lang)
            label = title_map[(rtype, rid)]
            links.append('<a class="s-card" href="%s"><div class="c"><b>%s</b></div></a>' % (K.esc(href), K.esc(label)))
        if links:
            related_html = '<section class="k-related"><h2>%s</h2><div class="s-grid">%s</div></section>' % (
                "相关阅读" if lang == "zh" else "Related", "".join(links))
    body = ('<main class="s-main"><div class="s-kicker">%s · %s</div><h1 class="s-title">%s</h1>'
            '<div class="s-sub">%s</div>%s<div class="s-note">%s</div>%s%s%s</main>'
            % (section_label, K.esc(type_label), K.esc(title), K.esc(years), hero, html_body,
               facts_html, sources_html, related_html))
    return K.page(site_key, lang, path, title, first_para(item["body"], lang) or title, body, image=og_image)


def century_cards(lang):
    """Retired cross-site directory block.

    The shared header already exposes every site; repeating five large site
    cards on content indexes made the pages look like a portal rather than a
    reading surface. Keep the helper as a no-op for older callers.
    """
    return ""


HOME_DESCS = {
    "paint": ("每天一张画，按编辑排期轮换；章节、流派、艺术家与作品目录，按年代与主题整理成可读的绘画史。",
              "A painting a day on an editorial schedule, plus chapters, movements, artists and a readable history of painting by period and theme."),
    "painting": ("每天一种技法，配作品图版与三步要点；从起稿、罩染到修复，把画室里的做法讲成可以上手的一节。",
                 "A technique a day with plates and three steps, from underpainting and glazing to conservation, explained as a lesson you can try."),
    "photo": ("每天一张照片与一段影像档案；时代、摄影家、展览与主题并置，让照片回到它被拍下和传播的现场。",
              "A photograph and a dossier a day, with eras, photographers, exhibitions and themes set beside the moment the image was made and circulated."),
    "photography": ("每天一道工艺，配示例影像与步骤；从银版、蓝晒到数字传感器，把摄影的技术路径拆成可复现的一节。",
                    "A process a day with sample images and steps, from daguerreotype and cyanotype to digital sensors, broken into reproducible lessons."),
}


def build_home_body(site_key, lang, records):
    if site_key == "paint":
        return HD.home_paint(lang, records, IMAGES)
    if site_key == "painting":
        return HD.home_painting(lang, records, IMAGES, RECORD_INDEX)
    if site_key == "photo":
        return HD.home_photo(lang, records, IMAGES)
    if site_key == "photography":
        return HD.home_photography(lang, records, IMAGES)
    return None


def build_content_site(site_key, repo, section, types, label_zh, label_en, records=None,
                       defer_finish=False, course_spec=None):
    """Build one content site.

    ``defer_finish=True`` returns (files, paths) without writing, so that the
    photo site can merge links/stories before a single finish_site call.
    """
    items = collection_pages(repo, site_key, section, types, None)
    files = {}
    paths = ["/", "/%s/" % section]
    by_type = {}
    for it in items:
        by_type.setdefault(it["type"], []).append(it)
    for lang in ("zh", "en"):
        title = SITE_TITLES[site_key][0 if lang == "zh" else 1]
        home = build_home_body(site_key, lang, records or []) if records else None
        if home:
            body, og = home
            desc = HOME_DESCS[site_key][0 if lang == "zh" else 1]
            files[K.lang_path("/", lang).lstrip("/") + "index.html"] = K.page(
                site_key, lang, "/", title, desc, body, extra_head=HD.HOME_HEAD, image=og)
            files[K.lang_path("/%s/" % section, lang).lstrip("/") + "index.html"] = K.page(
                site_key, lang, "/%s/" % section, title, desc, body, extra_head=HD.HOME_HEAD, image=og)
        else:
            cards = []
            for type_key, group in by_type.items():
                links = []
                for it in group:
                    years = K.esc(item_years(it["meta"], lang))
                    year_html = "<span>%s</span>" % years if years else ""
                    links.append(
                        '<a class="s-card" href="%s"><div class="c"><b>%s</b>%s</div></a>'
                        % (K.esc(K.lang_path("/%s/%s/%s.html" % (section, type_key, it["meta"].get("id")), lang)),
                           K.esc(item_title(it["meta"], lang)), year_html))
                cards.append("<h2>%s</h2><div class='s-grid'>%s</div>" % (
                    K.esc(TYPE_LABELS.get(type_key, (type_key, type_key))[0 if lang == "zh" else 1]), "".join(links)))
            body = ('<main class="s-main"><div class="s-kicker">%s</div><h1 class="s-title">%s</h1>'
                    '<p class="s-lede">%s</p>%s%s</main>'
                    % (K.esc(label_zh if lang == "zh" else label_en), K.esc(title),
                       K.esc("%d 篇" % len(items) if lang == "zh" else "%d articles" % len(items)),
                       "".join(cards), century_cards(lang)))
            files[K.lang_path("/", lang).lstrip("/") + "index.html"] = K.page(site_key, lang, "/", title, first_para("", lang) or title, body)
            files[K.lang_path("/%s/" % section, lang).lstrip("/") + "index.html"] = K.page(site_key, lang, "/%s/" % section, title, title, body)
    for it in items:
        path = "/%s/%s/%s.html" % (section, it["type"], it["meta"].get("id"))
        paths.append(path)
        for lang in ("zh", "en"):
            files[K.lang_path(path, lang).lstrip("/")] = article_page(site_key, lang, section, it["type"], it, items)
    if course_spec:
        cfiles, cpaths = build_course_pages(site_key, course_spec)
        files.update(cfiles)
        paths.extend(cpaths)
    # Photography history library indexes (/history/<type>/index.html).
    if site_key == "photo" and section == "history":
        for type_key, group in by_type.items():
            idx_path = "/%s/%s/" % (section, type_key)
            paths.append(idx_path)
            for lang in ("zh", "en"):
                label = TYPE_LABELS.get(type_key, (type_key, type_key))[0 if lang == "zh" else 1]
                cards = []
                for it in group:
                    years = K.esc(item_years(it["meta"], lang))
                    year_html = "<span>%s</span>" % years if years else ""
                    cards.append(
                        '<a class="s-card" href="%s"><div class="c"><b>%s</b>%s</div></a>'
                        % (K.esc(K.lang_path("/%s/%s/%s.html" % (section, type_key, it["meta"].get("id")), lang)),
                           K.esc(item_title(it["meta"], lang)), year_html))
                body = ('<main class="s-main"><div class="s-kicker">%s</div><h1 class="s-title">%s</h1>'
                        '<p class="s-lede">%s</p><div class="s-grid">%s</div></main>'
                        % (K.esc(label if lang == "zh" else "Photography history"),
                           K.esc(label),
                           K.esc("%d 篇" % len(group) if lang == "zh" else "%d entries" % len(group)),
                           "".join(cards)))
                files[K.lang_path(idx_path, lang).lstrip("/") + "index.html"] = K.page(
                    site_key, lang, idx_path, label + " · " + SITE_TITLES[site_key][0 if lang == "zh" else 1],
                    "%s — %d 篇" % (label, len(group)) if lang == "zh" else "%s — %d entries" % (label, len(group)),
                    body)
    if defer_finish:
        return files, paths
    return finish_site(site_key, files, paths)


def build_photo_links(records):
    files = {}
    paths = ["/", "/links/"]
    links = [r for r in records if r["collection"] == "links"]
    for lang in ("zh", "en"):
        title = SITE_TITLES["photo"][0 if lang == "zh" else 1]
        cards = "".join(card_html(r, lang, "photo") for r in links)
        body = ('<main class="s-main"><h1 class="s-title">%s</h1><div class="s-grid">%s</div></main>'
                % (K.esc("外链卡" if lang == "zh" else "External link cards"), cards))
        files[K.lang_path("/links/", lang).lstrip("/") + "index.html"] = K.page("photo", lang, "/links/", title, title, body)
    for r in links:
        path = record_path(r)
        paths.append(path)
        for lang in ("zh", "en"):
            files[K.lang_path(path, lang).lstrip("/")] = record_page(r, lang, links)
    return files, paths


def load_story_en():
    p = PHOTO / "i18n" / "stories.en.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


STORY_EN = {}


def story_image(item_id, records_by_id):
    rec = records_by_id.get(item_id)
    if rec:
        return image_url(rec)
    hit = IMAGES.get(item_id)
    if hit:
        cent = hit["century"]
        rel = hit["target"].replace("\\", "/").split("/images/%s/" % cent, 1)[-1]
        return "https://%s.chenhua.net/%s" % (cent, rel), "https://%s.chenhua.net/thumbs/%s" % (cent, rel)
    return "", ""


def record_credit(rec, lang):
    """Build a short human credit line for a record: creator · source · license.

    Used by story/today hero figcaptions so展示页 carries the same署名 as the
    century record page (audit P0-B). Returns "" when nothing reliable exists.
    """
    if not rec:
        return ""
    meta = rec["meta"]
    parts = []
    creator = meta_en(meta, "creator") if lang == "en" else K.pick(meta, "creator", "zh")
    if creator and creator != CREATOR_UNKNOWN:
        parts.append(creator)
    source = meta_en(meta, "source_short") if lang == "en" else K.pick(meta, "source_short", "zh")
    if source:
        parts.append(source)
    lic = meta_en(meta, "license") if lang == "en" else meta.get("license")
    if lic:
        parts.append(lic)
    return " · ".join(str(x) for x in parts if x)


def story_page(story, lang, records_by_id):
    meta = story["meta"]
    sid = meta["id"]
    tr = STORY_EN.get(sid, {})
    # zh pages render the md title (Chinese source); en pages use the
    # stories.en.json translation. Falling back to en.json on a zh page
    # showed English titles on Chinese story pages.
    title = clean_title((tr.get("title") if lang == "en" else None) or meta.get("title") or sid)
    subtitle = (tr.get("subtitle") if lang == "en" else None) or meta.get("subtitle") or ""
    date_label = meta.get("date_label") or meta.get("date") or ""
    place = meta.get("place") or ""
    chapters = meta.get("chapters") or []
    if lang == "en" and tr.get("chapters"):
        en_ch = tr["chapters"]
        if isinstance(en_ch, dict):
            chapters = [
                {"title": en_ch.get(str(i), {}).get("title", ch.get("title", "")),
                 "text": en_ch.get(str(i), {}).get("text", ""),
                 "items": ch.get("items") or []}
                for i, ch in enumerate(chapters)
            ]
    image, thumb = story_image(meta.get("cover"), records_by_id)
    fig = ""
    if image:
        # alt follows the page language: zh pages carry the Chinese title.
        # figcaption carries date + credit (audit P0-B): 展示页与世纪记录页署名一致.
        cover_rec = records_by_id.get(meta.get("cover"))
        credit = record_credit(cover_rec, lang)
        cap = date_label + (" · " + credit if credit else "")
        fig = ('<figure class="s-figure"><img src="%s" alt="%s" fetchpriority="high" decoding="async">'
               '<figcaption>%s</figcaption></figure>' % (K.esc(thumb or image), K.esc(title), K.esc(cap)))
    parts = []
    for ch in chapters:
        items = []
        for item in ch.get("items") or []:
            iid = item.get("id")
            img, th = story_image(iid, records_by_id)
            rec = records_by_id.get(iid)
            cap = item.get("caption") or iid
            if lang == "en":
                cap = (item.get("caption_en")
                       or (record_title(rec["meta"], "en") if rec else "")
                       or cap)
            href = ""
            if rec and rec["collection"] in ("photos", "paintings", "objects"):
                href = K.origin(century_of(rec["meta"])) + K.lang_path(record_path(rec), lang)
            inner = ('<img src="%s" alt="%s" loading="lazy" decoding="async"><div class="c"><b>%s</b></div>'
                     % (K.esc(th or img), K.esc(cap), K.esc(cap))) if img else ('<div class="c"><b>%s</b></div>' % K.esc(cap))
            items.append('<a class="s-card" href="%s">%s</a>' % (K.esc(href), inner) if href else '<div class="s-card">%s</div>' % inner)
        parts.append('<section class="s-note"><h2>%s</h2><p>%s</p><div class="s-grid">%s</div></section>'
                     % (K.esc(ch.get("title", "")), K.esc(ch.get("text", "")), "".join(items)))
    path = "/stories/%s.html" % sid
    body = ('<main class="s-main"><div class="s-kicker">%s · %s</div><h1 class="s-title">%s</h1>'
            '<div class="s-sub">%s%s</div>%s%s</main>'
            % ("影像档案" if lang == "zh" else "Visual dossier", K.esc(date_en(meta) if lang == "en" else date_label), K.esc(title),
               K.esc(subtitle), (" · " + K.esc(place)) if place else "", fig, "".join(parts)))
    desc = subtitle if len(subtitle) >= 20 else title
    return K.page("photo", lang, path, title, desc, body, og_type="article", image=image)


def build_stories(records):
    global STORY_EN
    STORY_EN = load_story_en()
    stories = [r for r in records if r["collection"] == "stories"]
    by_id = {r["meta"]["id"]: r for r in records}
    files = {}
    paths = ["/stories/"]
    for lang in ("zh", "en"):
        cards = []
        for s in sorted(stories, key=lambda r: str(r["meta"].get("date") or ""), reverse=True):
            meta = s["meta"]
            tr = STORY_EN.get(meta["id"], {})
            title = clean_title(tr.get("title") or meta.get("title") or meta["id"])
            img, th = story_image(meta.get("cover"), by_id)
            pic = ('<img src="%s" alt="%s" loading="lazy" decoding="async">' % (K.esc(th or img), K.esc(title))) if img else ""
            cards.append('<a class="s-card" href="%s">%s<div class="c"><b>%s</b><span>%s</span></div></a>'
                         % (K.esc(K.lang_path("/stories/%s.html" % meta["id"], lang)), pic,
                            K.esc(title), K.esc(date_en(meta) if lang == "en" else (meta.get("date_label") or meta.get("date") or ""))))
        body = ('<main class="s-main"><h1 class="s-title">%s</h1><div class="s-grid">%s</div></main>'
                % ("影像档案" if lang == "zh" else "Visual dossiers", "".join(cards)))
        files[K.lang_path("/stories/", lang).lstrip("/") + "index.html"] = K.page(
            "photo", lang, "/stories/", "影像档案" if lang == "zh" else "Visual dossiers",
            "摄影故事" if lang == "zh" else "Photography stories", body)
    for s in stories:
        path = "/stories/%s.html" % s["meta"]["id"]
        paths.append(path)
        for lang in ("zh", "en"):
            files[K.lang_path(path, lang).lstrip("/")] = story_page(s, lang, by_id)
    return files, paths


def _library_pick(items, salt):
    """A deterministic daily image pick for a collection card."""
    candidates = []
    for rec in items:
        image, _thumb = image_url(rec, century_of(rec["meta"]))
        if image:
            candidates.append(rec)
    if not candidates:
        return None
    return random.Random(date.today().toordinal() * 131 + salt).choice(candidates)


def _library_ai_pick(items):
    """Prefer AI images with a readable subject over near-black studies."""
    preferred = {"light-dust", "dust-glass", "ash-salt", "paper-iron", "leaf-mirror", "window-night"}
    pool = [x for x in items if x.get("meta", {}).get("id") in preferred] or items
    return random.Random(date.today().toordinal() * 131 + 99).choice(pool) if pool else None


def _library_card(site_key, lang, count, rec=None, ai_meta=None):
    meta = K.site_meta(site_key)
    title = meta["zh"] if lang == "zh" else meta["en"]
    tagline = meta["tagline_zh"] if lang == "zh" else meta["tagline_en"]
    href = K.page_url(site_key, "/", lang)
    image = ""
    alt = title
    if ai_meta:
        image = str(ai_meta.get("image") or "")
        if image.startswith("/"):
            image = "https://aiera.chenhua.net" + image
        alt = K.pick(ai_meta, "alt", lang, title)
    elif rec:
        image, _thumb = image_url(rec, century_of(rec["meta"]))
        alt = record_title(rec["meta"], lang) or title
    pic = ('<img class="lib-card-img" src="%s" alt="%s" loading="eager" decoding="async">'
           % (K.esc(image), K.esc(alt))) if image else '<span class="lib-card-img lib-card-fallback"></span>'
    count_text = ("%d 条记录" if lang == "zh" else "%d records") % count
    go = "进入影像库 →" if lang == "zh" else "Enter collection →"
    return ('<a class="lib-card" href="%s" aria-label="%s">%s<div class="lib-card-copy">'
            '<span class="lib-card-kicker">%s · %s</span>'
            '<span class="lib-card-title">%s</span>'
            '<span class="lib-card-desc">%s</span>'
            '<span class="lib-card-go">%s</span></div></a>'
            % (K.esc(href), K.esc(title + " · " + count_text), pic,
               K.esc(count_text), K.esc(tagline), K.esc(title), K.esc(tagline), K.esc(go)))


def _today_articles():
    path = ROOT / "repos" / "core" / "data" / "today_articles.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _sentence_chunks(text, max_chars=900, chunk_chars=280):
    """Split a long paragraph into readable blocks without cutting mid-sentence."""
    text = (text or "").strip()
    if not text:
        return []
    parts = [x.strip() for x in re.split(r"(?<=[。！？.!?])\s*", text) if x.strip()]
    out, cur = [], ""
    for part in parts:
        if cur and len(cur) + len(part) > chunk_chars:
            out.append(cur)
            cur = part
        else:
            cur = (cur + part).strip()
        if sum(len(x) for x in out) + len(cur) >= max_chars:
            break
    if cur and sum(len(x) for x in out) < max_chars:
        out.append(cur)
    return out


def _thumbs(url):
    """Swap a full-size century-site image URL for its /thumbs/ channel.

    today pages and homepages are image-led; the audit (P2-3) asked for
    thumbnails on the list/strip surfaces. Falls back to the original URL
    when the path does not follow the century-site layout.
    """
    m = re.match(r"(https://[a-z0-9]+\.chenhua\.net)/(photos|paintings)/(.+)$", str(url or ""))
    if not m:
        return url
    return "%s/thumbs/%s/%s" % (m.group(1), m.group(2), m.group(3))


def _rec_by_image_url(url):
    """Reverse-lookup a record from a century-site image URL (today pages).

    today_days.json carries image URLs, not record ids; to credit the hero
    image (audit P0-B) we match the basename against RECORD_INDEX by
    re-running image_url() for each record. Cached per build.
    """
    url = str(url or "")
    if not url:
        return None
    cache = getattr(_rec_by_image_url, "_cache", None)
    if cache is None:
        cache = {}
        _rec_by_image_url._cache = cache
    if url in cache:
        return cache[url]
    base = url.rsplit("/", 1)[-1]
    stem = re.sub(r"-[0-9a-f]{8}\.(jpg|jpeg|png|webp)$", "", base)
    hit = None
    for rec in RECORD_INDEX.values():
        try:
            img, _th = image_url(rec)
        except Exception:
            continue
        if img and img.rsplit("/", 1)[-1] == base:
            hit = rec
            break
        if img and re.sub(r"-[0-9a-f]{8}\.(jpg|jpeg|png|webp)$", "", img.rsplit("/", 1)[-1]) == stem:
            hit = rec
            break
    cache[url] = hit
    return hit


def build_today_pages():
    """New canonical /today/ pages.

    The old story URLs are retired; these pages keep the daily image, title
    and description in a compact, image-led page of their own. No legacy
    redirect pages are generated.
    """
    files = {}
    paths = ["/today/"]
    articles = _today_articles()
    month_names_zh = ["一月", "二月", "三月", "四月", "五月", "六月",
                      "七月", "八月", "九月", "十月", "十一月", "十二月"]
    month_names_en = ["January", "February", "March", "April", "May", "June",
                      "July", "August", "September", "October", "November", "December"]
    for lang in ("zh", "en"):
        days = HD.today_days(lang)
        if not days:
            continue
        months = {}
        for item in days:
            mm = int(item["d"][:2])
            months.setdefault(mm, []).append(item)

        month_cards = []
        for mm in range(1, 13):
            items = months.get(mm, [])
            if not items:
                continue
            pick = next((x for x in items if x.get("i")), items[0])
            img = ('<img src="%s" alt="%s" loading="lazy" decoding="async">'
                   % (K.esc(_thumbs(pick.get("i") or "")), K.esc(pick.get("t") or ""))) if pick.get("i") else ""
            name = (month_names_zh if lang == "zh" else month_names_en)[mm - 1]
            href = K.lang_path("/today/%s.html" % pick["d"], lang)
            count_text = ("%d 天" if lang == "zh" else "%d days") % len(items)
            month_cards.append(
                '<a class="today-month" href="%s">%s<div class="today-month-c">'
                '<b>%s</b><span>%s</span></div></a>'
                % (K.esc(href), img, K.esc(name), K.esc(count_text)))
        body = ('<main class="s-main today-index"><p class="s-kicker">%s</p>'
                '<h1 class="s-title">%s</h1><p class="s-lede">%s</p>'
                '<div class="today-months">%s</div></main>'
                % (K.esc("366 DAYS · ON THIS DAY" if lang == "en" else "366 天 · 历史上的今天"),
                   K.esc("历史上的今天" if lang == "zh" else "On this day"),
                   K.esc("按月份进入每天的影像；每一天只保留一张主图与一段说明。"
                         if lang == "zh" else
                         "Enter each day by month; every day keeps one lead image and a short note."),
                   "".join(month_cards)))
        first_img = _thumbs(next((x.get("i") for x in days if x.get("i")), ""))
        files[K.lang_path("/today/", lang).lstrip("/") + "index.html"] = K.page(
            "main", lang, "/today/", "历史上的今天" if lang == "zh" else "On this day",
            "366 天，每天一张影像与一段说明。" if lang == "zh"
            else "366 days, each with one image and a short note.",
            body, image=first_img)

        for item in days:
            path = "/today/%s.html" % item["d"]
            if path not in paths:
                paths.append(path)
            title = item.get("t") or ("历史上的今天" if lang == "zh" else "On this day")
            article = (articles.get(item["d"]) or {}).get(lang) or {}
            desc = (article.get("intro") or item.get("desc") or "").strip()
            if title and desc.startswith(title):
                desc = desc[len(title):].lstrip("。:： ")
            if not desc:
                desc = ("这一天的一张影像与一段说明。" if lang == "zh"
                        else "One image and a short note for this day.")
            mm, dd = item["d"].split("-")
            date_caption = (("%d 月 %d 日" % (int(mm), int(dd))) if lang == "zh"
                            else ("%s %d" % (month_names_en[int(mm) - 1], int(dd))))
            # figcaption carries date + credit (audit P0-B): reverse-lookup the
            # record from the image URL so today pages credit the hero image.
            _credit_rec = _rec_by_image_url(item.get("i"))
            _credit = record_credit(_credit_rec, lang)
            _cap = date_caption + (" · " + _credit if _credit else "")
            figure = ('<figure class="s-figure"><img src="%s" alt="%s" loading="eager" decoding="async">'
                      '<figcaption>%s</figcaption></figure>'
                      % (K.esc(_thumbs(item.get("i") or "")), K.esc(title), K.esc(_cap))) if item.get("i") else ""
            article_html = ""
            full = (article.get("full") or "").strip()
            rest = full[len(desc):].strip() if full.startswith(desc) else ""
            paras = _sentence_chunks(rest)
            if paras:
                article_html += "".join("<p>%s</p>" % K.esc(p) for p in paras)
            for idx, sec in enumerate((article.get("sections") or [])[:2]):
                p = (sec.get("p") or "").strip()
                if not p:
                    continue
                label = (("背景" if idx == 0 else "经过") if lang == "zh"
                         else ("Background" if idx == 0 else "What happened"))
                article_html += '<h2 class="today-subhead">%s</h2><p>%s</p>' % (
                    K.esc(label), K.esc(p[:1200]))
            if article_html:
                article_html = '<div class="today-article">%s</div>' % article_html
            body = ('<main class="s-main today-main"><p class="s-kicker">%s</p>'
                    '<h1 class="s-title">%s</h1><p class="s-lede">%s</p>%s%s'
                    '<p class="s-note"><a href="%s">%s →</a></p></main>'
                    % (K.esc("ON THIS DAY · %s" % item["d"]),
                       K.esc(title), K.esc(desc), figure, article_html,
                       K.esc(K.lang_path("/images/", lang)),
                       K.esc("进入图片库" if lang == "zh" else "Enter the image library")))
            files[K.lang_path(path, lang).lstrip("/")] = K.page(
                "main", lang, path, title, desc, body, image=_thumbs(item.get("i") or ""))
    return files, paths


def build_photo_timeline():
    p = PHOTO / "data" / "timeline-events.json"
    if not p.exists():
        return {}, []
    payload = json.loads(p.read_text(encoding="utf-8"))
    events = payload.get("events") or []
    files = {}
    for lang in ("zh", "en"):
        title = "摄影史时间轴" if lang == "zh" else "Photography Timeline"
        desc = ("从 1826 年至今的 200 个作品纪年节点。" if lang == "zh"
                else "Two hundred dated works from 1826 to the present.")
        rows = []
        for ev in events:
            href = K.esc(K.lang_path(ev.get("link") or "/history/works/", lang))
            if lang == "zh":
                label = K.esc(ev.get("event_zh") or ev.get("title_zh") or "")
            else:
                label = K.esc(ev.get("event_en") or ev.get("title_en") or "")
            rows.append('<li><span class="t-year">%s</span> <a href="%s">%s</a></li>'
                        % (K.esc(ev.get("year_label") or ev.get("year") or ""), href, label))
        body = ('<main class="s-main"><div class="s-kicker">%s</div><h1 class="s-title">%s</h1>'
                '<p class="s-lede">%s</p><ol class="timeline-list">%s</ol></main>'
                % ("摄影史 · 时间轴" if lang == "zh" else "Photography history · Timeline",
                   title, desc, "".join(rows)))
        path = "/timeline/"
        files[K.lang_path(path, lang).lstrip("/") + "index.html"] = K.page(
            "photo", lang, path, title, desc, body)
    return files, ["/timeline/"]


def main():
    records = load_records()
    RECORD_INDEX.clear()
    RECORD_INDEX.update({r["meta"]["id"]: r for r in records if r.get("meta", {}).get("id")})
    counts, by_site = build_records(records)
    print("record sites", counts)

    paint_files = build_content_site("paint", PAINT, "history",
                                     ("chapters", "movements", "artists", "periods", "regions", "trails",
                                      "pigments", "tools", "media", "supports", "methods", "trade",
                                      "institutions", "exhibitions", "criticism", "theory", "controversies",
                                      "color-theory", "conservation", "routes", "timeline"),
                                     "绘画史", "Painting history", records=records)
    painting_files = build_content_site("painting", PAINT, "craft",
                                        ("techniques", "readings", "dialogues", "exercises", "glossary", "materials", "conservation", "looking", "curriculum"),
                                        "学画画", "Learn painting", records=records,
                                        course_spec=PAINT_LEARN_SPEC if (PAINT / "craft_course" / "stages.json").exists() else None)
    photo_files, photo_paths = build_content_site(
        "photo", PHOTO, "history",
        ("eras", "chapters", "movements", "photographers", "exhibitions", "regions", "trails", "themes",
         "technology", "works", "books", "institutions"),
        "摄影史", "Photography history", records=records, defer_finish=True,
        course_spec=PHOTO_HISTORY_SPEC if (PHOTO / "history_course" / "stages.json").exists() else None)
    photography_files = build_content_site("photography", PHOTO, "craft",
                                           ("processes", "readings", "exercises", "glossary", "gear", "exposure", "printing", "color", "digital", "workflow",
                                            "composition", "light", "genres", "film"),
                                           "学拍照", "Learn photography", records=records,
                                           course_spec=PHOTO_CRAFT_SPEC if (PHOTO / "craft_course" / "stages.json").exists() else None)
    print("content sites", paint_files, painting_files, len(photo_files), photography_files)

    # photo links and stories are merged into the photo site output; finish_site
    # generates the sitemap/robots/legal/404 once for the whole site, so no
    # hand-rolled sitemap rebuild is needed (a missing column would otherwise
    # silently drop pages from sitemap.xml).
    link_files, link_paths = build_photo_links(records)
    story_files, story_paths = build_stories(records)
    timeline_files, timeline_paths = build_photo_timeline()
    photo_files = finish_site("photo", {**photo_files, **link_files, **story_files, **timeline_files},
                              photo_paths + link_paths + story_paths + timeline_paths)

    # Legacy movement redirect pages are intentionally retired. Old URLs
    # return 404; no thin redirect or old-page shell is generated.

    # AI guide + AI image archive
    ai_files = build_ai_site()
    aiera_files = build_aiera_site()
    counts["aiera"] = aiera_files
    print("ai sites", ai_files, aiera_files)

    # main portal
    files = {}
    today_files, today_paths = build_today_pages()
    files.update(today_files)
    cards = [
        ("paint", "绘画史", "Painting History", "章节、流派、艺术家与作品目录"),
        ("painting", "学画画", "Learn to Paint", "材料、技法、修复与观看"),
        ("photo", "摄影史", "Photography History", "时代、摄影家、展览与作品目录"),
        ("photography", "学拍照", "Learn Photography", "工艺、曝光、冲洗与数字工作流"),
        ("ai", "AI 画图", "AI Images", "生成方法、配方与声明"),
    ]
    for lang in ("zh", "en"):
        home = HD.home_main(lang, records, IMAGES)
        if home:
            home_body, home_og = home
            home_desc = ("每天一张画、一张照片、历史上的今天与一节短课；从图像进入历史，也从技法进入观看。"
                         if lang == "zh" else
                         "A painting, a photograph, an on-this-day page and a short lesson every day; enter history through images and technique through looking.")
            files[K.lang_path("/", lang).lstrip("/") + "index.html"] = K.page(
                "main", lang, "/", "尘画" if lang == "zh" else "Frame & Grain",
                home_desc, home_body, extra_head=HD.HOME_HEAD, image=home_og)
        else:
            grid = "".join(
                '<a class="s-card" href="%s"><div class="c"><b>%s</b><span>%s</span></div></a>'
                % (K.esc(K.page_url(key, "/", lang)), K.esc(z if lang == "zh" else e), K.esc(d))
                for key, z, e, d in cards)
            body = ('<main class="s-main"><div class="s-kicker">%s</div><h1 class="s-title">%s</h1>'
                    '<p class="s-lede">%s</p><div class="s-grid">%s</div></main>'
                    % ("尘画" if lang == "zh" else "Frame & Grain",
                       K.esc("尘归尘，画归画" if lang == "zh" else "Image as history"),
                       K.esc("历史影像的索引、叙事与学习方法。" if lang == "zh" else "An index, narrative and learning resource for historical images."),
                       grid))
            files[K.lang_path("/", lang).lstrip("/") + "index.html"] = K.page("main", lang, "/", "尘画" if lang == "zh" else "Frame & Grain",
                                                                              "历史影像索引" if lang == "zh" else "Historical image index", body)
        # images portal: one full-bleed image per collection, chosen daily
        ai_images = ai_load("images")
        library_picks = {
            key: _library_pick(by_site[key], idx)
            for idx, key in enumerate(RECORD_SITES) if key != "aiera"
        }
        ai_pick = _library_ai_pick(ai_images)
        lib_cards = []
        for key in RECORD_SITES:
            if key == "aiera":
                lib_cards.append(_library_card(key, lang, len(ai_images), ai_meta=(ai_pick["meta"] if ai_pick else None)))
            else:
                rec = library_picks.get(key)
                lib_cards.append(_library_card(key, lang, len(by_site[key]), rec=rec))
        lib = "".join(lib_cards)
        hero_pics = []
        for key in RECORD_SITES:
            if key == "aiera":
                if not ai_pick:
                    continue
                src = str(ai_pick["meta"].get("image") or "")
                if src.startswith("/"):
                    src = "https://aiera.chenhua.net" + src
                alt = K.pick(ai_pick["meta"], "alt", lang, K.site_meta(key)["zh" if lang == "zh" else "en"])
            else:
                rec = library_picks.get(key)
                if not rec:
                    continue
                src, _thumb = image_url(rec, century_of(rec["meta"]))
                alt = record_title(rec["meta"], lang)
            if src:
                hero_pics.append((src, alt))
        hero_pic = (hero_pics[date.today().toordinal() % len(hero_pics)]
                    if hero_pics else None)
        hero_media = ('<div class="hd-hero-media lib-hero-media"><img src="%s" alt="%s" '
                      'fetchpriority="high" decoding="async"></div>'
                      % (K.esc(hero_pic[0]), K.esc(hero_pic[1]))) if hero_pic else ""
        hero = ('<section class="hd-hero lib-hero">%s<div class="hd-hero-in">'
                '<div class="hd-kicker">%s</div><h1>%s</h1>'
                '<p class="hd-dek">%s</p><div class="hd-meta"><span>%s</span></div>'
                '</div></section>'
                % (hero_media, K.esc("INDEX · FIVE COLLECTIONS"),
                   K.esc("图片库" if lang == "zh" else "Image Library"),
                   K.esc("按世纪与来源进入。每个入口都用一张当日选取的代表影像作为封面。" if lang == "zh"
                         else "Enter by century or source. Each door uses a representative image selected for the day."),
                   K.esc("5 个影像库 · 每天更换封面" if lang == "zh" else "5 collections · new covers each day")))
        body = ('<main class="hd lib-home">%s<div class="s-main lib-main">'
                '<div class="lib-grid">%s</div></div></main>' % (hero, lib))
        files[K.lang_path("/images/", lang).lstrip("/") + "index.html"] = K.page(
            "main", lang, "/images/", "图片库" if lang == "zh" else "Image Library",
            "按世纪与来源进入五个影像库；每个入口以一张当日选取的代表作品为封面，先看图像，再读记录。"
            if lang == "zh" else
            "Enter five image libraries by century or source; each door opens with a representative work selected for the day. Look first, then read the record.",
            body, extra_head='<link rel="stylesheet" href="/assets/home.css?v=%s">' % K.BUILD_ID)
    finish_site("main", files, ["/", "/images/"] + today_paths)

    report = {"record_sites": counts, "records": len(records)}
    (DATA / "v32-build.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
