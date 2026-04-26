from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from app.application.shared.preconditions import ensure_unmodified
from app.application.shared.unit_of_work import UnitOfWorkFactory
from app.application.slides.dto import SlideDeckDTO
from app.application.trash.use_cases import trash_deck
from app.domain.shared.ids import new_id, resolve_id
from app.domain.slides.entities import Slide, SlideDeck
from app.domain.slides.errors import DeckNotFoundError
from app.domain.spaces.errors import SpaceNotFoundError


@dataclass(frozen=True)
class CreateDeckCommand:
    space_id: UUID
    title: str
    id: UUID | None = None


@dataclass(frozen=True)
class UpdateDeckCommand:
    deck_id: UUID
    title: str | None = None
    if_match: str | None = None


@dataclass(frozen=True)
class AddSlideCommand:
    deck_id: UUID
    title: str = "New slide"
    body: str = ""
    background: str = "#ffffff"
    id: UUID | None = None


@dataclass(frozen=True)
class UpdateSlideCommand:
    deck_id: UUID
    slide_id: UUID
    title: str | None = None
    body: str | None = None
    background: str | None = None
    if_match: str | None = None


@dataclass(frozen=True)
class RemoveSlideCommand:
    deck_id: UUID
    slide_id: UUID


class CreateDeck:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    async def execute(self, command: CreateDeckCommand) -> SlideDeckDTO:
        async with self._uow_factory() as uow:
            if await uow.spaces.get(command.space_id) is None:
                raise SpaceNotFoundError("Space was not found.")
            deck_id = resolve_id(command.id)
            existing = await uow.decks.get(deck_id)
            if existing is not None:
                return SlideDeckDTO.from_entity(existing)
            deck = SlideDeck.create(id=deck_id, space_id=command.space_id, title=command.title)
            deck.add_slide(Slide(id=new_id(), title="Title slide", body="Start your story", background="#ffffff"))
            await uow.decks.add(deck)
            await uow.commit()
            return SlideDeckDTO.from_entity(deck)


class UpdateDeck:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    async def execute(self, command: UpdateDeckCommand) -> SlideDeckDTO:
        async with self._uow_factory() as uow:
            deck = await uow.decks.get(command.deck_id)
            if deck is None:
                raise DeckNotFoundError("Deck was not found.")
            ensure_unmodified(command.if_match, deck.updated_at)
            if command.title is not None:
                deck.rename(command.title)
            await uow.decks.update(deck)
            await uow.commit()
            return SlideDeckDTO.from_entity(deck)


class DeleteDeck:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    async def execute(self, deck_id: UUID) -> None:
        async with self._uow_factory() as uow:
            deck = await uow.decks.get(deck_id)
            if deck is None:
                raise DeckNotFoundError("Deck was not found.")
            await trash_deck(uow, deck.space_id, deck)
            await uow.decks.delete(deck_id)
            await uow.commit()


class AddSlide:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    async def execute(self, command: AddSlideCommand) -> SlideDeckDTO:
        async with self._uow_factory() as uow:
            deck = await uow.decks.get(command.deck_id)
            if deck is None:
                raise DeckNotFoundError("Deck was not found.")
            slide_id = resolve_id(command.id)
            if any(s.id == slide_id for s in deck.slides):
                return SlideDeckDTO.from_entity(deck)
            slide = Slide(id=slide_id, title=command.title, body=command.body, background=command.background)
            deck.add_slide(slide)
            await uow.decks.update(deck)
            await uow.commit()
            return SlideDeckDTO.from_entity(deck)


class UpdateSlide:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    async def execute(self, command: UpdateSlideCommand) -> SlideDeckDTO:
        async with self._uow_factory() as uow:
            deck = await uow.decks.get(command.deck_id)
            if deck is None:
                raise DeckNotFoundError("Deck was not found.")
            ensure_unmodified(command.if_match, deck.updated_at)
            deck.update_slide(
                command.slide_id,
                title=command.title,
                body=command.body,
                background=command.background,
            )
            await uow.decks.update(deck)
            await uow.commit()
            return SlideDeckDTO.from_entity(deck)


class RemoveSlide:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    async def execute(self, command: RemoveSlideCommand) -> SlideDeckDTO:
        async with self._uow_factory() as uow:
            deck = await uow.decks.get(command.deck_id)
            if deck is None:
                raise DeckNotFoundError("Deck was not found.")
            deck.remove_slide(command.slide_id)
            await uow.decks.update(deck)
            await uow.commit()
            return SlideDeckDTO.from_entity(deck)


class ListDecks:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    async def execute(self, space_id: UUID) -> list[SlideDeckDTO]:
        async with self._uow_factory() as uow:
            decks = await uow.decks.list_for_space(space_id)
            return [SlideDeckDTO.from_entity(d) for d in decks]


class GetDeck:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    async def execute(self, deck_id: UUID) -> SlideDeckDTO:
        async with self._uow_factory() as uow:
            deck = await uow.decks.get(deck_id)
            if deck is None:
                raise DeckNotFoundError("Deck was not found.")
            return SlideDeckDTO.from_entity(deck)
