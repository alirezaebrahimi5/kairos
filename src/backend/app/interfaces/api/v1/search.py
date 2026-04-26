"""Cross-entity search endpoint.

Single `/api/v1/search` route that fans out across all text-bearing
repositories in the active space, returning a flat, ranked list of hits.
Used by the frontend command palette and the global search bar.
"""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from app.application.search.use_cases import GlobalSearch, SearchHit
from app.infrastructure.search.fts import SqliteFullTextSearch
from app.infrastructure.unit_of_work import sqlalchemy_uow_factory

router = APIRouter(prefix="/search", tags=["search"])


class SearchHitResponse(BaseModel):
    kind: str
    id: UUID
    space_id: UUID
    title: str
    snippet: str
    score: int

    @classmethod
    def from_hit(cls, h: SearchHit) -> SearchHitResponse:
        return cls(
            kind=h.kind,
            id=h.id,
            space_id=h.space_id,
            title=h.title,
            snippet=h.snippet,
            score=h.score,
        )


class SearchResponse(BaseModel):
    query: str
    space_id: UUID
    hits: list[SearchHitResponse]


def _get_global_search() -> GlobalSearch:
    return GlobalSearch(sqlalchemy_uow_factory, fulltext=SqliteFullTextSearch())


@router.get("", response_model=SearchResponse)
async def global_search(
    space_id: UUID,
    q: str = Query(min_length=1, max_length=200),
    limit: int = Query(default=50, ge=1, le=200),
    uc: GlobalSearch = Depends(_get_global_search),
) -> SearchResponse:
    hits = await uc.execute(space_id=space_id, query=q, limit=limit)
    return SearchResponse(
        query=q,
        space_id=space_id,
        hits=[SearchHitResponse.from_hit(h) for h in hits],
    )
