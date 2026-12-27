"""
Fast O(L) Prefix Trie for ranked Telugu word suggestions and prefix completion.
Uses __slots__ for minimal memory footprint over 65,000+ word lexicons.
Pure Python stdlib — zero external dependencies.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple


class _TrieNode:
    __slots__ = ("children", "words", "top_subtree")

    def __init__(self) -> None:
        self.children: Dict[str, _TrieNode] = {}
        # Ranked (score, word) pairs (lower score = higher priority/frequency)
        self.words: List[Tuple[int, str]] = []
        self.top_subtree: List[Tuple[int, str]] = []


class PrefixTrie:
    """
    Character-level Prefix Trie with precomputed top-K subtree caching.

    - `insert(key, word, rank)`: O(L) insertion while maintaining top-K ranked words.
    - `exact(key, limit)`: O(L) exact-key lookup ordered by frequency rank.
    - `prefix(prefix_key, limit)`: O(L) prefix lookup returning highest-ranked unique words.
    """

    def __init__(self, max_per_node: int = 6) -> None:
        self._root = _TrieNode()
        self._max_per_node = max(1, max_per_node)
        self._size = 0

    def __len__(self) -> int:
        return self._size

    def _insert_ranked(self, bucket: List[Tuple[int, str]], rank: int, word: str) -> None:
        limit = self._max_per_node
        for i, (existing_rank, existing_word) in enumerate(bucket):
            if existing_word == word:
                if rank < existing_rank:
                    bucket[i] = (rank, word)
                    bucket.sort(key=lambda item: item[0])
                return
        if len(bucket) < limit:
            bucket.append((rank, word))
            if len(bucket) > 1 and rank < bucket[-2][0]:
                bucket.sort(key=lambda item: item[0])
        elif rank < bucket[-1][0]:
            bucket[-1] = (rank, word)
            bucket.sort(key=lambda item: item[0])

    def insert(self, key: str, word: str, rank: int = 0) -> None:
        """Insert `(key, word)` with integer frequency `rank` (lower = more frequent)."""
        if not key or not word:
            return
        node = self._root
        self._insert_ranked(node.top_subtree, rank, word)
        for ch in key:
            nxt = node.children.get(ch)
            if nxt is None:
                nxt = _TrieNode()
                node.children[ch] = nxt
            node = nxt
            self._insert_ranked(node.top_subtree, rank, word)
        self._insert_ranked(node.words, rank, word)
        self._size += 1

    def _walk(self, key: str) -> Optional[_TrieNode]:
        node = self._root
        for ch in key:
            node = node.children.get(ch)
            if node is None:
                return None
        return node

    def exact(self, key: str, limit: int = 6) -> List[str]:
        """Return exact matches for `key` ordered by frequency rank (O(L))."""
        if not key:
            return []
        node = self._walk(key)
        if node is None or not node.words:
            return []
        return [w for _, w in node.words[:limit]]

    def prefix(self, prefix_key: str, limit: int = 6) -> List[str]:
        """Return top-ranked matches starting with `prefix_key` (O(L))."""
        if not prefix_key:
            return []
        node = self._walk(prefix_key)
        if node is None or not node.top_subtree:
            return []
        return [w for _, w in node.top_subtree[:limit]]
