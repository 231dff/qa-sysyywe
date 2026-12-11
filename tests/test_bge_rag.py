"""
本地 BGE-M3 共享单例与 RAG 稠密向量检索测试
"""
from __future__ import annotations

import json
from pathlib import Path

import rag as rag_mod
from rag import KnowledgeBase, _hash_features
from utils.embeddings import get_embedder_info, get_shared_embedder, resolve_bge_m3_path


class TestSharedBgeM3Rag:
    def test_resolve_local_bge_m3_path(self):
        p = resolve_bge_m3_path()
        assert p is not None
        assert p.name == "bge-m3"
        assert (p / "config.json").exists()

    def test_shared_singleton_identity(self):
        m1 = get_shared_embedder()
        m2 = get_shared_embedder()
        assert m1 is not None
        assert m1 is m2
        info = get_embedder_info()
        assert info["backend"] == "bge-m3"
        assert info["dim"] == 1024

    def test_dense_bge_m3_weak_semantic_recall(self, monkeypatch):
        monkeypatch.delenv("RAG_USE_TRANSFORMERS", raising=False)
        kb = KnowledgeBase(collection_name="test_bge_dense", in_memory=True)
        kb.add_documents(
            [
                "公司报销流程：员工需在每月25日前提交上月报销单据，附发票原件。",
                "招聘流程：技术岗位需两轮技术面试加一轮 HR 面试，最终 offer 由部门负责人审批。",
                "信息安全规范：员工不得将生产数据导出到个人设备，密钥须存入密码管理器。",
            ],
            metadatas=[
                {"source": "制度-报销"},
                {"source": "制度-招聘"},
                {"source": "制度-安全"},
            ],
        )
        assert len(kb._docs) == 3
        assert len(kb._docs[0]["embedding"]) == 1024
        assert kb._docs[0]["metadata"]["embedding_model"] == "bge-m3"
        assert kb._docs[0]["metadata"]["embedding_dim"] == 1024

        # 强语义改写召回（旧 256 维哈希在 rag-weak-03 上会漏）
        hit_recruit = kb.search("想招一个工程师", top_k=1)
        assert hit_recruit[0]["metadata"]["source"] == "制度-招聘"

        hit_reimburse = kb.search("我出差花了钱怎么要回来", top_k=1)
        assert hit_reimburse[0]["metadata"]["source"] == "制度-报销"

    def test_auto_reindex_from_legacy_256_hash_kb(self, tmp_path: Path, monkeypatch):
        monkeypatch.delenv("RAG_USE_TRANSFORMERS", raising=False)
        legacy_file = tmp_path / "legacy.json"
        legacy_docs = [
            {
                "id": "legacy_1",
                "text": "私募基金管理人不得向投资者承诺保本保收益。",
                "embedding": _hash_features("私募基金管理人不得向投资者承诺保本保收益。"),
                "metadata": {"source": "合规制度", "doc_id": "d1", "entity_ids": []},
            }
        ]
        legacy_file.write_text(json.dumps(legacy_docs, ensure_ascii=False), encoding="utf-8")

        kb = KnowledgeBase(persist_dir=tmp_path, collection_name="legacy", in_memory=False)
        assert len(kb._docs[0]["embedding"]) == 256

        hits = kb.search("可以保证本金不亏损吗", top_k=1)
        assert len(hits) == 1
        assert hits[0]["metadata"]["source"] == "合规制度"
        assert len(kb._docs[0]["embedding"]) == 1024
        assert kb._docs[0]["metadata"]["embedding_model"] == "bge-m3"

    def test_explicit_disable_falls_back_to_hash(self, monkeypatch):
        monkeypatch.setenv("RAG_USE_TRANSFORMERS", "0")
        assert rag_mod.get_embedder() is None
        kb = KnowledgeBase(collection_name="test_hash_optout", in_memory=True)
        kb.add_documents(["测试回退到256维哈希特征。"], metadatas=[{"source": "hash"}])
        assert len(kb._docs[0]["embedding"]) == 256
        assert kb._docs[0]["metadata"]["embedding_model"] == "hash-256"
