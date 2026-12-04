"""向量检索最小演示：纯 Python 标准库，零依赖、零 API key。

完整走一遍 RAG 的检索环节四步：
  1. 文本 → 向量（这里用字符 bigram + TF-IDF 权重；真实场景换成 embedding 模型）
  2. 向量入库（SQLite，真实场景换成 pgvector）
  3. 查询 → 向量 → 余弦相似度
  4. 按相似度排序返回 top-k

运行：python vector_demo.py
"""
import math
import json
import sqlite3
from collections import Counter

# ========== 1. 模拟语料（模仿你平台里真实的历史记录）==========
DOCS = [
    {"id": "r1", "kind": "复盘", "date": "2026-11-20", "text": "AI 导诊项目遇到本地大模型部署的性能瓶颈，RAG 知识库检索速度慢，需要优化向量化方案"},
    {"id": "r2", "kind": "复盘", "date": "2026-11-27", "text": "随访系统合规校验完成 36 份表格，下周和产品对齐诊疗树的需求边界"},
    {"id": "n1", "kind": "笔记", "date": "2026-11-28", "text": "读了 RAG 相关的文章，理解了向量数据库和语义检索的原理，准备在本地搭一个知识库"},
    {"id": "n2", "kind": "笔记", "date": "2026-12-01", "text": "学习大模型私有化部署，关注显存占用和推理延迟，测试了几个开源模型"},
    {"id": "p1", "kind": "项目", "date": "2026-10-15", "text": "面试作品集网站，整理四个医疗信息化实习项目，重点突出产品设计能力"},
    {"id": "l1", "kind": "记录", "date": "2026-12-03", "text": "今天优化了个人平台的界面按钮质感，加了内高光和分层投影"},
]

# ========== 2. 文本向量化 ==========
# 中文没有空格分词，这里用「相邻两个字符」做 token，是最简单的向量化方式。
# 真实场景用 embedding 模型（bge-m3 等）输出 768/1024 维语义向量，
# 好处是「求职」「找工作」这种用词不同但意思相近的也能匹配上。
def tokenize(text):
    text = text.lower().replace(" ", "")
    return [text[i:i + 2] for i in range(len(text) - 1)]


def build_idf(docs):
    """IDF：出现在越少文档里的词越重要，抑制「的」「了」这类高频无意义字。"""
    n = len(docs)
    df = Counter()
    for doc in docs:
        df.update(set(tokenize(doc["text"])))
    return {term: math.log((n + 1) / (cnt + 1)) + 1 for term, cnt in df.items()}


def to_vector(text, idf):
    """TF-IDF 向量：词频 × 逆文档频率，再归一化成长度 1 的单位向量。"""
    tokens = tokenize(text)
    tf = Counter(tokens)
    vec = {t: tf[t] * idf.get(t, 1.0) for t in tf}
    norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
    return {t: v / norm for t, v in vec.items()}


# ========== 3. 相似度计算 ==========
def cosine(a, b):
    """余弦相似度：两个单位向量的点积，1 最相似，0 无关。"""
    if len(a) > len(b):
        a, b = b, a
    return sum(v * b.get(t, 0) for t, v in a.items())


# ========== 4. 向量入库 + 检索 ==========
def main():
    idf = build_idf(DOCS)
    conn = sqlite3.connect(":memory:")
    conn.execute("""CREATE TABLE vectors (
        id TEXT PRIMARY KEY, kind TEXT, date TEXT, text TEXT, vec TEXT
    )""")
    for doc in DOCS:
        vec = to_vector(doc["text"], idf)
        conn.execute(
            "INSERT INTO vectors VALUES (?,?,?,?,?)",
            (doc["id"], doc["kind"], doc["date"], doc["text"], json.dumps(vec, ensure_ascii=False)),
        )

    queries = [
        "大模型部署太慢怎么优化",
        "之前研究过什么知识库技术",
        "求职准备得怎么样了",
        "界面按钮怎么做得好看",
    ]
    for q in queries:
        qvec = to_vector(q, idf)
        results = []
        for row in conn.execute("SELECT id, kind, date, text, vec FROM vectors"):
            score = cosine(qvec, json.loads(row[4]))
            results.append((score, row[0], row[1], row[2], row[3]))
        results.sort(reverse=True)
        print(f"\n查询：{q}")
        for score, rid, kind, date, text in results[:3]:
            print(f"  {score:.3f}  [{kind} {date}] {text[:42]}")

    conn.close()


if __name__ == "__main__":
    main()
