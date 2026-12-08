from rag.reranking import create_reranker
from rag.retrieval import SearchResult

results = [
    SearchResult(content='GST registration required for turnover above 20 lakhs', source='gov_in', metadata={'category': 'tax'}, score=0.7),
    SearchResult(content='How to file GST returns online step by step', source='blog_post', metadata={'category': 'tax'}, score=0.6),
    SearchResult(content='MSME registration benefits', source='gov_in', metadata={'category': 'msme'}, score=0.8),
    SearchResult(content='Invoice format GST compliance', source='blog_post', metadata={'category': 'tax'}, score=0.5),
]

reranker = create_reranker(
    strategy='combined',
    source_priority={'gov_in': 1.0, 'blog_post': 0.3},
    metadata_boosts={'category': {'tax': 0.8}},
)

reranked = reranker.rerank('GST registration', results)
print('Combined:')
for r in reranked:
    print(f'  rank={r.rank} score={r.metadata.get("rerank_score",0):.3f} src={r.source}')

reranker2 = create_reranker(strategy='term_overlap')
reranked2 = reranker2.rerank('GST registration process', results)
print('Term overlap:')
for r in reranked2:
    print(f'  rank={r.rank} score={r.metadata.get("rerank_score",0):.3f} src={r.source}')

reranker3 = create_reranker(strategy='backend_score')
reranked3 = reranker3.rerank('GST registration', results)
print('Backend score:')
for r in reranked3:
    print(f'  rank={r.rank} score={r.metadata.get("rerank_score",0):.3f} src={r.source}')