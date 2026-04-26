"""Factories that build application use cases for MCP tools.

MCP tools are stateless adapters: each call instantiates the use case
through these builders so tests can substitute the Unit of Work
factory if needed.
"""

from __future__ import annotations

from app.application.calendar.use_cases import CreateEvent, DeleteEvent, GetEvent, ListEvents, UpdateEvent
from app.application.chat.use_cases import Chat
from app.application.docs.use_cases import CreateDoc, DeleteDoc, GetDoc, ListDocs, UpdateDoc
from app.application.drive.use_cases import (
    CreateFile,
    CreateFolder,
    DeleteDriveItem,
    GetDriveItem,
    ListDrive,
    UpdateDriveItem,
)
from app.application.mail.use_cases import DeleteMail, DraftMail, GetMail, ListMail, SendMail, UpdateMail
from app.application.notes.use_cases import CreateNote, DeleteNote, GetNote, ListNotes, UpdateNote
from app.application.sheets.use_cases import CreateSheet, DeleteSheet, GetSheet, ListSheets, UpdateSheet
from app.application.slides.use_cases import (
    AddSlide,
    CreateDeck,
    DeleteDeck,
    GetDeck,
    ListDecks,
    RemoveSlide,
    UpdateDeck,
    UpdateSlide,
)
from app.application.spaces.use_cases import CreateSpace, DeleteSpace, GetSpace, ListSpaces, UpdateSpace
from app.application.shared.unit_of_work import UnitOfWorkFactory
from app.infrastructure.unit_of_work import sqlalchemy_uow_factory

_uow: UnitOfWorkFactory = sqlalchemy_uow_factory


def set_uow_factory(factory: UnitOfWorkFactory) -> None:
    """Override the default unit-of-work factory (useful for tests)."""
    global _uow
    _uow = factory


def build_create_space() -> CreateSpace: return CreateSpace(_uow)
def build_update_space() -> UpdateSpace: return UpdateSpace(_uow)
def build_delete_space() -> DeleteSpace: return DeleteSpace(_uow)
def build_list_spaces() -> ListSpaces: return ListSpaces(_uow)
def build_get_space() -> GetSpace: return GetSpace(_uow)

def build_create_doc() -> CreateDoc: return CreateDoc(_uow)
def build_update_doc() -> UpdateDoc: return UpdateDoc(_uow)
def build_delete_doc() -> DeleteDoc: return DeleteDoc(_uow)
def build_list_docs() -> ListDocs: return ListDocs(_uow)
def build_get_doc() -> GetDoc: return GetDoc(_uow)

def build_create_note() -> CreateNote: return CreateNote(_uow)
def build_update_note() -> UpdateNote: return UpdateNote(_uow)
def build_delete_note() -> DeleteNote: return DeleteNote(_uow)
def build_list_notes() -> ListNotes: return ListNotes(_uow)
def build_get_note() -> GetNote: return GetNote(_uow)

def build_create_event() -> CreateEvent: return CreateEvent(_uow)
def build_update_event() -> UpdateEvent: return UpdateEvent(_uow)
def build_delete_event() -> DeleteEvent: return DeleteEvent(_uow)
def build_list_events() -> ListEvents: return ListEvents(_uow)
def build_get_event() -> GetEvent: return GetEvent(_uow)

def build_create_folder() -> CreateFolder: return CreateFolder(_uow)
def build_create_file() -> CreateFile: return CreateFile(_uow)
def build_update_drive() -> UpdateDriveItem: return UpdateDriveItem(_uow)
def build_delete_drive() -> DeleteDriveItem: return DeleteDriveItem(_uow)
def build_list_drive() -> ListDrive: return ListDrive(_uow)
def build_get_drive() -> GetDriveItem: return GetDriveItem(_uow)

def build_draft_mail() -> DraftMail: return DraftMail(_uow)
def build_send_mail() -> SendMail: return SendMail(_uow)
def build_update_mail() -> UpdateMail: return UpdateMail(_uow)
def build_delete_mail() -> DeleteMail: return DeleteMail(_uow)
def build_list_mail() -> ListMail: return ListMail(_uow)
def build_get_mail() -> GetMail: return GetMail(_uow)

def build_create_sheet() -> CreateSheet: return CreateSheet(_uow)
def build_update_sheet() -> UpdateSheet: return UpdateSheet(_uow)
def build_delete_sheet() -> DeleteSheet: return DeleteSheet(_uow)
def build_list_sheets() -> ListSheets: return ListSheets(_uow)
def build_get_sheet() -> GetSheet: return GetSheet(_uow)

def build_create_deck() -> CreateDeck: return CreateDeck(_uow)
def build_update_deck() -> UpdateDeck: return UpdateDeck(_uow)
def build_delete_deck() -> DeleteDeck: return DeleteDeck(_uow)
def build_list_decks() -> ListDecks: return ListDecks(_uow)
def build_get_deck() -> GetDeck: return GetDeck(_uow)
def build_add_slide() -> AddSlide: return AddSlide(_uow)
def build_update_slide() -> UpdateSlide: return UpdateSlide(_uow)
def build_remove_slide() -> RemoveSlide: return RemoveSlide(_uow)

def build_chat() -> Chat: return Chat(_uow)
