"""全球学术平台导航（90+ 站点）+ 一键跨站检索。

每条记录包含：名称 / 官网 / 地区 / 定位说明 / 检索模板（{q} 会被替换成关键词）。
没有检索模板的站点在检索时自动降级为「限定站点的 Google Scholar 搜索」，
保证任何一个平台都能从 App 里一键带着关键词打开。
"""
from typing import Any, Dict, List
from urllib.parse import quote_plus, urlparse

P = [
    # ---------------- 全学科综合 ----------------
    ("中国知网 CNKI", "https://www.cnki.net", "综合", "国内", "中文期刊、学位论文、会议、报纸、专利全覆盖",
     "https://kns.cnki.net/kns8s/defaultresult/index?kw={q}"),
    ("万方数据", "https://www.wanfangdata.com.cn", "综合", "国内", "理工、医学、工程与学位论文，知网核心补充",
     "https://s.wanfangdata.com.cn/paper?q={q}"),
    ("维普网 CQVIP", "https://www.cqvip.com", "综合", "国内", "老牌中文科技期刊平台，支持期刊检索与查重",
     "https://qikan.cqvip.com/Qikan/Search/Index?key={q}"),
    ("百度学术", "https://xueshu.baidu.com", "综合", "国内", "免费中英文聚合搜索，支持引用导出",
     "https://xueshu.baidu.com/s?wd={q}"),
    ("国家哲学社会科学文献中心", "https://www.ncpssd.org", "综合", "国内", "国家级公益平台，海量社科期刊全文免费", ""),
    ("Google Scholar", "https://scholar.google.com", "综合", "国外", "全球覆盖最全的免费学术引擎",
     "https://scholar.google.com/scholar?q={q}"),
    ("Web of Science", "https://www.webofscience.com", "综合", "国外", "SCI/SSCI/A&HCI 权威引文库", ""),
    ("Scopus", "https://www.scopus.com", "综合", "国外", "全球最大文摘与引文库，会议与交叉学科更全",
     "https://www.scopus.com/results/results.uri?src=s&sot=b&sdt=b&s={q}"),
    ("ScienceDirect", "https://www.sciencedirect.com", "综合", "国外", "爱思唯尔全文库，理工医学社科 2000+ 期刊",
     "https://www.sciencedirect.com/search?qs={q}"),
    ("SpringerLink", "https://link.springer.com", "综合", "国外", "最大的 STM 在线资源平台，期刊与电子书",
     "https://link.springer.com/search?query={q}"),
    ("Wiley Online Library", "https://onlinelibrary.wiley.com", "综合", "国外", "化学、材料、生命科学与商科顶刊",
     "https://onlinelibrary.wiley.com/action/doSearch?AllField={q}"),
    ("ProQuest / PQDT", "https://www.proquest.com", "综合", "国外", "欧美高校硕博学位论文核心库", ""),
    ("Semantic Scholar", "https://www.semanticscholar.org", "综合", "国外", "免费 AI 学术引擎，图表预览与引用脉络",
     "https://www.semanticscholar.org/search?q={q}"),

    # ---------------- 理科 ----------------
    ("MathSciNet", "https://mathscinet.ams.org", "理科", "国外", "美国数学会权威文摘与评论库", ""),
    ("zbMATH Open", "https://zbmath.org", "理科", "国外", "欧洲数学会主办，完全免费开放", "https://zbmath.org/?q={q}"),
    ("Project Euclid", "https://projecteuclid.org", "理科", "国外", "理论数学、应用数学与统计学期刊",
     "https://projecteuclid.org/search?q={q}"),
    ("APS Journals", "https://journals.aps.org", "理科", "国外", "美国物理学会，PRL / PRX 等顶刊",
     "https://journals.aps.org/search?q={q}"),
    ("AIP Publishing", "https://pubs.aip.org", "理科", "国外", "应用物理、光学与流体物理核心库",
     "https://pubs.aip.org/search-results?q={q}"),
    ("IOPscience", "https://iopscience.iop.org", "理科", "国外", "英国物理学会，凝聚态/等离子体/核物理",
     "https://iopscience.iop.org/search?query={q}"),
    ("NASA ADS", "https://ui.adsabs.harvard.edu", "理科", "国外", "天文、天体物理与空间科学必备免费检索",
     "https://ui.adsabs.harvard.edu/search/q={q}"),
    ("ACS Publications", "https://pubs.acs.org", "理科", "国外", "美国化学会，JACS 等化学顶刊",
     "https://pubs.acs.org/action/doSearch?AllField={q}"),
    ("RSC Publishing", "https://pubs.rsc.org", "理科", "国外", "英国皇家化学会，有机/无机/材料化学",
     "https://pubs.rsc.org/en/results?searchtext={q}"),
    ("SciFinder-n", "https://scifinder-n.cas.org", "理科", "国外", "化学结构式与反应路径检索", ""),
    ("Reaxys", "https://www.reaxys.com", "理科", "国外", "化合物性质与合成路线实验数据", ""),
    ("AGU Publications", "https://agupubs.onlinelibrary.wiley.com", "理科", "国外", "地球物理、大气、海洋与行星科学", ""),
    ("GeoScienceWorld", "https://pubs.geoscienceworld.org", "理科", "国外", "地质学与地球科学综合全文平台", ""),

    # ---------------- 工科 ----------------
    ("IEEE Xplore", "https://ieeexplore.ieee.org", "工科", "国外", "计算机、电子、通信与自动化全球第一库",
     "https://ieeexplore.ieee.org/search/searchresult.jsp?queryText={q}"),
    ("ACM Digital Library", "https://dl.acm.org", "工科", "国外", "计算机科学权威库，论文与代码数据集关联",
     "https://dl.acm.org/action/doSearch?AllField={q}"),
    ("DBLP", "https://dblp.org", "工科", "国外", "计算机文献目录索引，查顶会极快", "https://dblp.org/search?q={q}"),
    ("OpenReview", "https://openreview.net", "工科", "国外", "ICLR/NeurIPS 等顶会公开审稿与论文",
     "https://openreview.net/search?term={q}"),
    ("Engineering Village (EI)", "https://www.engineeringvillage.com", "工科", "国外", "工程索引 EI Compendex 权威平台", ""),
    ("CiteSeerX", "https://citeseerx.ist.psu.edu", "工科", "国外", "免费计算机与信息科学数字图书馆",
     "https://citeseerx.ist.psu.edu/search_result?query={q}"),
    ("ASME Digital Collection", "https://asmedigitalcollection.asme.org", "工科", "国外", "美国机械工程师学会全文库", ""),
    ("ASCE Library", "https://ascelibrary.org", "工科", "国外", "美国土木工程师学会核心库", ""),
    ("AIAA ARC", "https://arc.aiaa.org", "工科", "国外", "美国航空航天学会，航空航天与推进技术", ""),

    # ---------------- 商科 ----------------
    ("EBSCO (BSP/BSC)", "https://www.ebsco.com", "商科", "国外", "商学院标配：管理、金融、营销顶刊与行业报告", ""),
    ("ABI/INFORM", "https://www.proquest.com/abicomplete", "商科", "国外", "商业、经济与管理期刊与案例库", ""),
    ("Emerald Insight", "https://www.emerald.com/insight", "商科", "国外", "管理学、供应链、会计与金融",
     "https://www.emerald.com/insight/search?q={q}"),
    ("RePEc / IDEAS", "https://ideas.repec.org", "商科", "国外", "经济学最全免费门户，聚合工作论文",
     "https://ideas.repec.org/cgi-bin/htsearch?q={q}"),
    ("NBER", "https://www.nber.org", "商科", "国外", "宏观经济与实证金融最前沿工作论文",
     "https://www.nber.org/search?q={q}"),
    ("WRDS 沃顿数据", "https://wrds-www.wharton.upenn.edu", "商科", "国外", "CRSP / Compustat 等金融实证数据库", ""),
    ("Statista", "https://www.statista.com", "商科", "国外", "全球统计数据与市场研究", ""),
    ("CSMAR 国泰安", "https://data.csmar.com", "商科", "国内", "中国上市公司、财务与金融数据库", ""),
    ("Wind 万得", "https://www.wind.com.cn", "商科", "国内", "国内金融终端与经济数据权威", ""),
    ("EPS 数据平台", "https://www.epsnet.com.cn", "商科", "国内", "宏观经济、区域经济与统计年鉴", ""),
    ("人大复印报刊资料", "https://www.rdfybk.com", "商科", "国内", "经管与社科高质量中文论文精选", ""),

    # ---------------- 医学 ----------------
    ("PubMed", "https://pubmed.ncbi.nlm.nih.gov", "医学", "国外", "生物医学最权威免费检索，MeSH 精度高",
     "https://pubmed.ncbi.nlm.nih.gov/?term={q}"),
    ("Embase", "https://www.embase.com", "医学", "国外", "偏重药学与临床医学，Meta 分析必配 PubMed", ""),
    ("Cochrane Library", "https://www.cochranelibrary.com", "医学", "国外", "循证医学金标准，系统评价与临床试验",
     "https://www.cochranelibrary.com/search?q={q}"),
    ("Ovid", "https://ovidsp.ovid.com", "医学", "国外", "整合 LWW 期刊与多个临床数据库", ""),
    ("BioMed Central", "https://www.biomedcentral.com", "医学", "国外", "300 种开放获取生物医学期刊",
     "https://www.biomedcentral.com/search?query={q}"),
    ("SinoMed", "https://www.sinomed.ac.cn", "医学", "国内", "中国生物医学文献服务系统，中文 PubMed", ""),
    ("万方医学网", "https://med.wanfangdata.com.cn", "医学", "国内", "国内临床期刊、医学硕博论文与指南", ""),
    ("中华医学期刊全文库", "https://www.yiigle.com", "医学", "国内", "中华医学会系列杂志官方全文平台", ""),

    # ---------------- 人文 ----------------
    ("JSTOR", "https://www.jstor.org", "人文", "国外", "人文社科经典回溯库",
     "https://www.jstor.org/action/doBasicSearch?Query={q}"),
    ("Project MUSE", "https://muse.jhu.edu", "人文", "国外", "顶尖大学出版社联盟，人文社科期刊与专著", ""),
    ("Oxford Academic", "https://academic.oup.com", "人文", "国外", "牛津大学出版社，哲学/历史/古典学",
     "https://academic.oup.com/search-results?q={q}"),
    ("Cambridge Core", "https://www.cambridge.org/core", "人文", "国外", "剑桥大学出版社，人文历史与政治哲学",
     "https://www.cambridge.org/core/search?q={q}"),
    ("MLA Bibliography", "https://www.mla.org", "人文", "国外", "现代语言与文学研究国际核心索引", ""),
    ("中国国家数字图书馆", "https://www.nlc.cn", "人文", "国内", "国家级免费数字资源，古籍影像丰富", ""),
    ("读秀学术搜索", "https://www.duxiu.com", "人文", "国内", "中文图书、专著章节与文献传递", ""),
    ("爱如生 · 中国基本古籍库", "https://www.er07.com", "人文", "国内", "历代原始古籍文献必备数据库", ""),
    ("中华经典古籍库", "https://publish.ancientbooks.cn", "人文", "国内", "中华书局权威点校本古籍全文", ""),

    # ---------------- 社科 ----------------
    ("SAGE Journals", "https://journals.sagepub.com", "社科", "国外", "社会学、传播学、政治学顶刊大户",
     "https://journals.sagepub.com/action/doSearch?AllField={q}"),
    ("Taylor & Francis", "https://www.tandfonline.com", "社科", "国外", "人文社科与区域研究综合平台",
     "https://www.tandfonline.com/action/doSearch?AllField={q}"),
    ("APA PsycInfo", "https://www.apa.org/pubs/databases/psycinfo", "社科", "国外", "心理学与行为科学最权威数据库", ""),
    ("ERIC", "https://eric.ed.gov", "社科", "国外", "美国教育部免费教育学文献库", "https://eric.ed.gov/?q={q}"),
    ("HeinOnline", "https://home.heinonline.org", "社科", "国外", "国际法学期刊与历史法律文献", ""),
    ("Westlaw", "https://www.westlaw.com", "社科", "国外", "英美法系判例、法规与法学评论", ""),
    ("LexisNexis", "https://www.lexisnexis.com", "社科", "国外", "全球法律判例、商业新闻与法规", ""),
    ("北大法宝", "https://www.pkulaw.com", "社科", "国内", "国内法律法规、司法案例与法学期刊", ""),
    ("威科先行", "https://law.wkinfo.com.cn", "社科", "国内", "法律、财税与合规实务检索", ""),

    # ---------------- 预印本 ----------------
    ("arXiv", "https://arxiv.org", "预印本", "国外", "物理、数学、计算机、AI、量化金融与统计",
     "https://arxiv.org/search/?query={q}&searchtype=all"),
    ("bioRxiv", "https://www.biorxiv.org", "预印本", "国外", "生命科学与基础生物学主流预印本",
     "https://www.biorxiv.org/search/{q}"),
    ("medRxiv", "https://www.medrxiv.org", "预印本", "国外", "临床医学、公共卫生与健康科学",
     "https://www.medrxiv.org/search/{q}"),
    ("ChemRxiv", "https://chemrxiv.org", "预印本", "国外", "化学及交叉学科预印本",
     "https://chemrxiv.org/engage/chemrxiv/search-dashboard?text={q}"),
    ("SSRN", "https://www.ssrn.com", "预印本", "国外", "社科、经济、金融、法学与商科工作论文", ""),
    ("OSF Preprints", "https://osf.io/preprints", "预印本", "国外", "PsyArXiv / SocArXiv 等聚合平台", ""),
    ("TechRxiv", "https://www.techrxiv.org", "预印本", "国外", "IEEE 主办工程与技术预印本", ""),
    ("EngrXiv", "https://engrxiv.org", "预印本", "国外", "独立工程学科预印本", ""),
    ("Research Square", "https://www.researchsquare.com", "预印本", "国外", "综合多学科，与 Springer Nature 关联", ""),
    ("Preprints.org", "https://www.preprints.org", "预印本", "国外", "MDPI 运营，发布极快", ""),
    ("ChinaXiv", "https://chinaxiv.org", "预印本", "国内", "中科院科技论文预发布平台", ""),
    ("国家预印本平台 SinoXiv", "https://sinoxiv.napstic.cn", "预印本", "国内", "国家级科技论文预发布平台", ""),
    ("中国科技论文在线", "http://www.paper.edu.cn", "预印本", "国内", "教育部主办开放存取平台", ""),

    # ---------------- 开放获取与工具 ----------------
    ("DOAJ", "https://doaj.org", "开放获取", "国外", "1.7 万种同行评审开放获取期刊目录", ""),
    ("OALib", "https://www.oalib.com", "开放获取", "国外", "420 万篇免费全文，国内可直连", "https://www.oalib.com/search?q={q}"),
    ("ResearchGate", "https://www.researchgate.net", "开放获取", "国外", "学术社交网络，可直接向作者索要全文",
     "https://www.researchgate.net/search/publication?q={q}"),
    ("Unpaywall", "https://unpaywall.org", "开放获取", "国外", "自动检测付费论文的合法免费版本", ""),
    ("Sci-Hub", "https://sci-hub.se", "开放获取", "国外", "按 DOI 获取文献（注意版权合规）", ""),

    # ---------------- 工具型（本 App 已内置等价能力） ----------------
    ("Scholar Inbox", "https://www.scholar-inbox.com", "工具", "国外", "训练专属推荐模型的每日定制推送", ""),
    ("DeepWiki", "https://deepwiki.com", "工具", "国外", "把 GitHub 仓库变成可问答的架构 Wiki", ""),
    ("GitDiagram", "https://gitdiagram.com", "工具", "国外", "实时生成可交互 Mermaid 架构图", ""),
    ("hexagonmath", "https://hexagonmath.org", "工具", "国外", "数学论文聚合与结构化检索", ""),
    ("ar5iv", "https://ar5iv.org", "工具", "国外", "arXiv 论文转原生 HTML，公式排版不炸", ""),
    ("PDFMathTranslate", "https://github.com/PDFMathTranslate/PDFMathTranslate", "工具", "国外", "保排版双语 PDF 翻译（本 App 已内置）", ""),
    ("Paper2Code", "https://github.com/going-doer/Paper2Code", "工具", "国外", "多智能体论文转代码框架（本 App 已内置改进版）", ""),
    ("Paperscape", "https://paperscape.org", "工具", "国外", "论文宇宙可视化星图", ""),
]

CATEGORIES = ["综合", "理科", "工科", "商科", "医学", "人文", "社科", "预印本", "开放获取", "工具"]


def _rows() -> List[Dict[str, Any]]:
    out = []
    for name, url, cat, region, desc, search in P:
        out.append({
            "name": name, "url": url, "category": cat, "region": region,
            "desc": desc, "search": search,
        })
    return out


def all_platforms() -> List[Dict[str, Any]]:
    return _rows()


def grouped() -> List[Dict[str, Any]]:
    groups = {c: [] for c in CATEGORIES}
    for row in _rows():
        groups.setdefault(row["category"], []).append(row)
    return [{"category": c, "items": groups[c]} for c in CATEGORIES if groups.get(c)]


def search_url(name: str, query: str) -> str:
    q = quote_plus((query or "").strip())
    for row in _rows():
        if row["name"] == name or row["name"].startswith(name):
            if row["search"]:
                return row["search"].replace("{q}", q)
            host = urlparse(row["url"]).netloc or row["url"]
            return f"https://scholar.google.com/scholar?q={q}+site%3A{quote_plus(host)}"
    return f"https://scholar.google.com/scholar?q={q}"


def search(query: str, category: str = "", limit: int = 40) -> List[Dict[str, Any]]:
    q = (query or "").strip().lower()
    rows = _rows()
    if category:
        rows = [r for r in rows if r["category"] == category]
    if q:
        rows = [r for r in rows if q in (r["name"] + r["desc"]).lower()]
    return rows[:limit]
