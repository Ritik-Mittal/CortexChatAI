import logging
from typing import List, Dict, Any
import os

from dotenv import load_dotenv
from pymilvus import MilvusClient, DataType
from src.embeddings.embedding_generator import EmbeddedChunk

# =========================================================
# LOAD ENV
# =========================================================

load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# =========================================================
# MILVUS VECTOR DB
# =========================================================

class MilvusVectorDB:
    def __init__(
        self,
        collection_name: str = "notebook_lm",
        embedding_dim: int = 1536
    ):
        """
        OpenAI text-embedding-3-small = 1536 dims
        """

        self.uri = os.getenv("MILVUS_URI") or os.getenv("ZILLIZ_URI")
        self.token = os.getenv("MILVUS_TOKEN") or os.getenv("ZILLIZ_TOKEN")

        if not self.uri or not self.token:
            raise ValueError(
                "Missing MILVUS_URI / MILVUS_TOKEN in .env"
            )

        self.collection_name = collection_name
        self.embedding_dim = embedding_dim
        self.client = None

        self._connect()
        self._setup_collection()

    # =====================================================
    # CONNECT
    # =====================================================

    def _connect(self):
        try:
            self.client = MilvusClient(
                uri=self.uri,
                token=self.token
            )

            logger.info("Connected to Zilliz / Milvus Cloud")

        except Exception as e:
            logger.error(str(e))
            raise

    # =====================================================
    # COLLECTION
    # =====================================================

    def _setup_collection(self):
        try:
            if self.client.has_collection(
                collection_name=self.collection_name
            ):
                logger.info(
                    f"Collection exists: {self.collection_name}"
                )

                try:
                    self.client.load_collection(
                        collection_name=self.collection_name
                    )
                except:
                    pass

                return

            self._create_collection()

        except Exception as e:
            logger.error(f"Setup error: {str(e)}")
            raise

    def _create_collection(self):
        """
        Fresh collection create
        """

        schema = self.client.create_schema(
            auto_id=False,
            enable_dynamic_field=True
        )

        schema.add_field(
            field_name="id",
            datatype=DataType.VARCHAR,
            max_length=128,
            is_primary=True
        )

        schema.add_field(
            field_name="vector",
            datatype=DataType.FLOAT_VECTOR,
            dim=self.embedding_dim
        )

        schema.add_field(
            field_name="content",
            datatype=DataType.VARCHAR,
            max_length=8192
        )

        schema.add_field(
            field_name="source_file",
            datatype=DataType.VARCHAR,
            max_length=512
        )

        schema.add_field(
            field_name="source_type",
            datatype=DataType.VARCHAR,
            max_length=64
        )

        schema.add_field(
            field_name="page_number",
            datatype=DataType.INT32
        )

        schema.add_field(
            field_name="chunk_index",
            datatype=DataType.INT32
        )

        schema.add_field(
            field_name="start_char",
            datatype=DataType.INT32
        )

        schema.add_field(
            field_name="end_char",
            datatype=DataType.INT32
        )

        schema.add_field(
            field_name="metadata",
            datatype=DataType.JSON
        )

        schema.add_field(
            field_name="embedding_model",
            datatype=DataType.VARCHAR,
            max_length=128
        )

        self.client.create_collection(
            collection_name=self.collection_name,
            schema=schema
        )

        logger.info(
            f"Collection created: {self.collection_name}"
        )

        self.create_index()

    # =====================================================
    # INDEX
    # =====================================================

    def create_index(self):
        try:
            params = self.client.prepare_index_params()

            params.add_index(
                field_name="vector",
                metric_type="COSINE",
                index_type="AUTOINDEX",
                index_name="vector_index"
            )

            try:
                self.client.create_index(
                    collection_name=self.collection_name,
                    index_params=params
                )
            except:
                pass

            try:
                self.client.load_collection(
                    collection_name=self.collection_name
                )
            except:
                pass

            logger.info("Index ready")

        except Exception as e:
            logger.error(str(e))
            raise

    # =====================================================
    # INSERT
    # =====================================================

    def insert_embeddings(
        self,
        embedded_chunks: List[EmbeddedChunk]
    ) -> List[str]:

        if not embedded_chunks:
            return []

        try:
            rows = []

            for chunk in embedded_chunks:

                item = chunk.to_vector_db_format()

                # -----------------------------------
                # REQUIRED SAFE FIELDS
                # -----------------------------------

                item["id"] = str(item.get("id", ""))[:128]

                item["content"] = str(
                    item.get("content", "")
                )[:8000]

                item["source_file"] = str(
                    item.get("source_file", "unknown")
                )[:512]

                item["source_type"] = str(
                    item.get("source_type", "unknown")
                )[:64]

                item["page_number"] = (
                    item.get("page_number")
                    if item.get("page_number") is not None
                    else -1
                )

                item["chunk_index"] = (
                    item.get("chunk_index")
                    if item.get("chunk_index") is not None
                    else 0
                )

                item["start_char"] = (
                    item.get("start_char")
                    if item.get("start_char") is not None
                    else -1
                )

                item["end_char"] = (
                    item.get("end_char")
                    if item.get("end_char") is not None
                    else -1
                )

                # -----------------------------------
                # MAIN FIX (metadata required)
                # -----------------------------------

                item["metadata"] = (
                    item.get("metadata")
                    if isinstance(item.get("metadata"), dict)
                    else {}
                )

                item["embedding_model"] = str(
                    item.get("embedding_model", "unknown")
                )[:128]

                rows.append(item)

            self.client.insert(
                collection_name=self.collection_name,
                data=rows
            )

            ids = [r["id"] for r in rows]

            logger.info(f"Inserted {len(ids)} chunks")

            return ids

        except Exception as e:
            logger.error(f"Insert error: {str(e)}")
            raise

    # =====================================================
    # SEARCH
    # =====================================================

    def search(
        self,
        query_vector: List[float],
        limit: int = 5,
        filter_expr: str = None
    ) -> List[Dict[str, Any]]:

        try:
            results = self.client.search(
                collection_name=self.collection_name,
                data=[query_vector],
                anns_field="vector",
                limit=limit,
                filter=filter_expr,
                output_fields=[
                    "content",
                    "source_file",
                    "source_type",
                    "page_number",
                    "chunk_index",
                    "metadata"
                ]
            )

            output = []

            for row in results[0]:
                entity = row["entity"]

                output.append({
                    "id": row["id"],
                    "score": row["distance"],
                    "content": entity["content"],
                    "citation": {
                        "source_file": entity["source_file"],
                        "source_type": entity["source_type"],
                        "page_number": entity["page_number"],
                        "chunk_index": entity["chunk_index"]
                    },
                    "metadata": entity["metadata"]
                })

            return output

        except Exception as e:
            logger.error(f"Search error: {str(e)}")
            raise

    # =====================================================
    # DELETE SOURCE
    # =====================================================

    def delete_by_source(
        self,
        source_file: str
    ):
        try:
            expr = f'source_file == "{source_file}"'

            self.client.delete(
                collection_name=self.collection_name,
                filter=expr
            )

            logger.info(
                f"Deleted source: {source_file}"
            )

        except Exception as e:
            logger.error(str(e))

    # =====================================================
    # RESET WORKSPACE
    # =====================================================

    def drop_and_recreate(self):
        """
        Full reset
        """

        try:
            if self.client.has_collection(
                collection_name=self.collection_name
            ):
                self.client.drop_collection(
                    collection_name=self.collection_name
                )

                logger.info("Old collection dropped")

            self._create_collection()

            logger.info("Fresh collection ready")

        except Exception as e:
            logger.error(f"Reset error: {str(e)}")
            raise

    # =====================================================
    # DELETE COLLECTION
    # =====================================================

    def delete_collection(self):
        try:
            if self.client.has_collection(
                collection_name=self.collection_name
            ):
                self.client.drop_collection(
                    collection_name=self.collection_name
                )

                logger.info("Collection deleted")

        except Exception as e:
            logger.error(str(e))

    # =====================================================
    # CLOSE
    # =====================================================

    def close(self):
        try:
            if self.client:
                self.client.close()
                logger.info("Milvus connection closed")

        except Exception as e:
            logger.error(str(e))