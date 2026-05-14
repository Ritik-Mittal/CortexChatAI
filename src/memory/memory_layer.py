import os
import logging
from typing import List, Dict, Any, Optional

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# =========================================================
# OPTIONAL ZEP MEMORY LAYER
# =========================================================

class NotebookMemoryLayer:
    """
    Lightweight memory wrapper.

    If ZEP_API_KEY exists:
        uses Zep Cloud

    Else:
        falls back to in-memory session memory
    """

    def __init__(
        self,
        user_id: str,
        session_id: str
    ):

        self.user_id = user_id
        self.session_id = session_id

        self.zep_key = os.getenv(
            "ZEP_API_KEY"
        )

        self.enabled = False
        self.local_memory = []

        self.client = None

        if self.zep_key:
            self._init_zep()
        else:
            logger.info(
                "ZEP_API_KEY missing. "
                "Using local memory."
            )

    # -----------------------------------------------------

    def _init_zep(self):

        try:
            from zep_cloud.client import Zep
            from zep_cloud.types import Message

            self.client = Zep(
                api_key=self.zep_key
            )

            # Ensure user exists
            try:
                self.client.user.get(self.user_id)
            except Exception:
                try:
                    self.client.user.add(
                        user_id=self.user_id
                    )
                except Exception:
                    pass

            # Ensure thread exists
            try:
                self.client.thread.get(
                    thread_id=self.session_id
                )
            except Exception:
                try:
                    self.client.thread.create(
                        thread_id=self.session_id,
                        user_id=self.user_id
                    )
                except Exception:
                    pass

            self.enabled = True

            logger.info(
                "Zep memory enabled"
            )

        except Exception as e:

            logger.warning(
                f"Zep init failed: {e}"
            )

            self.enabled = False

    # -----------------------------------------------------

    def save_turn(
        self,
        user_query: str,
        assistant_response: str,
        metadata: Optional[
            Dict[str, Any]
        ] = None
    ):

        if self.enabled:

            try:
                from zep_cloud.types import Message

                self.client.thread.add_messages(
                    thread_id=self.session_id,
                    messages=[
                        Message(
                            role="user",
                            role_type="user",
                            content=user_query
                        ),
                        Message(
                            role="assistant",
                            role_type="assistant",
                            content=assistant_response
                        )
                    ]
                )

                return

            except Exception as e:

                logger.warning(
                    f"Zep save failed: {e}"
                )

        self.local_memory.append({
            "user": user_query,
            "assistant":
                assistant_response,
            "metadata":
                metadata or {}
        })

    # -----------------------------------------------------

    def get_context(
        self,
        query: str = ""
    ) -> str:

        if self.enabled:

            try:

                result = (
                    self.client.thread.get(
                        thread_id=
                            self.session_id
                    )
                )

                if (
                    hasattr(
                        result,
                        "messages"
                    )
                    and result.messages
                ):

                    lines = []

                    for m in (
                        result.messages[-8:]
                    ):
                        lines.append(
                            f"{m.role}: "
                            f"{m.content}"
                        )

                    return "\n".join(
                        lines
                    )

            except Exception as e:

                logger.warning(
                    f"Zep read failed: {e}"
                )

        # fallback local memory

        if not self.local_memory:
            return ""

        lines = []

        for item in self.local_memory[-8:]:

            lines.append(
                f"user: {item['user']}"
            )

            lines.append(
                f"assistant: "
                f"{item['assistant']}"
            )

        return "\n".join(lines)

    # -----------------------------------------------------

    def clear(self):

        self.local_memory = []

        if self.enabled:

            try:

                self.client.thread.delete(
                    thread_id=
                        self.session_id
                )

            except Exception:
                pass