"""FastAPI dependencies for wiring application use cases.

Each getter returns a fully-constructed use case bound to the
SQLAlchemy Unit of Work factory. Routes declare the dependencies they
need — they never touch repositories or the database directly.
"""

from __future__ import annotations

from app.application.calendar.use_cases import (
    CreateEvent,
    DeleteEvent,
    GetEvent,
    ListEvents,
    UpdateEvent,
)
from app.application.docs.use_cases import (
    CreateDoc,
    DeleteDoc,
    GetDoc,
    ListDocs,
    UpdateDoc,
)
from app.application.drive.use_cases import (
    CreateFile,
    CreateFolder,
    DeleteDriveItem,
    GetDriveItem,
    ListDrive,
    UpdateDriveItem,
    UploadDriveFile,
)
from app.infrastructure.storage import build_object_store
from app.application.mail.use_cases import (
    DeleteMail,
    DraftMail,
    GetMail,
    ListMail,
    SendMail,
    UpdateMail,
)
from app.application.notes.use_cases import (
    CreateNote,
    DeleteNote,
    GetNote,
    ListNotes,
    UpdateNote,
)
from app.application.sheets.use_cases import (
    CreateSheet,
    DeleteSheet,
    GetSheet,
    ListSheets,
    UpdateSheet,
)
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
from app.application.spaces.use_cases import (
    CreateSpace,
    DeleteSpace,
    GetSpace,
    ListSpaces,
    UpdateSpace,
)
from app.application.trash.use_cases import (
    EmptyTrash,
    ListTrash,
    PurgeTrashItem,
    RestoreTrashItem,
)
from app.infrastructure.unit_of_work import sqlalchemy_uow_factory


def get_create_space() -> CreateSpace: return CreateSpace(sqlalchemy_uow_factory)
def get_update_space() -> UpdateSpace: return UpdateSpace(sqlalchemy_uow_factory)
def get_delete_space() -> DeleteSpace: return DeleteSpace(sqlalchemy_uow_factory)
def get_list_spaces() -> ListSpaces: return ListSpaces(sqlalchemy_uow_factory)
def get_space() -> GetSpace: return GetSpace(sqlalchemy_uow_factory)

def get_create_doc() -> CreateDoc: return CreateDoc(sqlalchemy_uow_factory)
def get_update_doc() -> UpdateDoc: return UpdateDoc(sqlalchemy_uow_factory)
def get_delete_doc() -> DeleteDoc: return DeleteDoc(sqlalchemy_uow_factory)
def get_list_docs() -> ListDocs: return ListDocs(sqlalchemy_uow_factory)
def get_doc() -> GetDoc: return GetDoc(sqlalchemy_uow_factory)

def get_create_note() -> CreateNote: return CreateNote(sqlalchemy_uow_factory)
def get_update_note() -> UpdateNote: return UpdateNote(sqlalchemy_uow_factory)
def get_delete_note() -> DeleteNote: return DeleteNote(sqlalchemy_uow_factory)
def get_list_notes() -> ListNotes: return ListNotes(sqlalchemy_uow_factory)
def get_note() -> GetNote: return GetNote(sqlalchemy_uow_factory)

def get_create_event() -> CreateEvent: return CreateEvent(sqlalchemy_uow_factory)
def get_update_event() -> UpdateEvent: return UpdateEvent(sqlalchemy_uow_factory)
def get_delete_event() -> DeleteEvent: return DeleteEvent(sqlalchemy_uow_factory)
def get_list_events() -> ListEvents: return ListEvents(sqlalchemy_uow_factory)
def get_event() -> GetEvent: return GetEvent(sqlalchemy_uow_factory)

def get_create_folder() -> CreateFolder: return CreateFolder(sqlalchemy_uow_factory)
def get_create_file() -> CreateFile: return CreateFile(sqlalchemy_uow_factory)
def get_update_drive() -> UpdateDriveItem: return UpdateDriveItem(sqlalchemy_uow_factory)
def get_delete_drive() -> DeleteDriveItem:
    return DeleteDriveItem(sqlalchemy_uow_factory, build_object_store())
def get_list_drive() -> ListDrive: return ListDrive(sqlalchemy_uow_factory)
def get_drive_item() -> GetDriveItem: return GetDriveItem(sqlalchemy_uow_factory)
def get_upload_drive() -> UploadDriveFile:
    return UploadDriveFile(sqlalchemy_uow_factory, build_object_store())

def get_draft_mail() -> DraftMail: return DraftMail(sqlalchemy_uow_factory)
def get_send_mail() -> SendMail:
    from app.application.mail.providers import (
        NullEmailProvider,
        SmtpEmailProvider,
        SmtpSettings,
    )
    from app.config import get_settings

    s = get_settings()
    provider = (
        SmtpEmailProvider(
            SmtpSettings(
                host=s.smtp_host,
                port=s.smtp_port,
                username=s.smtp_username,
                password=s.smtp_password,
                use_starttls=s.smtp_use_starttls,
            )
        )
        if s.smtp_host and s.smtp_username
        else NullEmailProvider()
    )
    return SendMail(sqlalchemy_uow_factory, email_provider=provider)
def get_update_mail() -> UpdateMail: return UpdateMail(sqlalchemy_uow_factory)
def get_delete_mail() -> DeleteMail: return DeleteMail(sqlalchemy_uow_factory)
def get_list_mail() -> ListMail: return ListMail(sqlalchemy_uow_factory)
def get_mail() -> GetMail: return GetMail(sqlalchemy_uow_factory)

def get_create_sheet() -> CreateSheet: return CreateSheet(sqlalchemy_uow_factory)
def get_update_sheet() -> UpdateSheet: return UpdateSheet(sqlalchemy_uow_factory)
def get_delete_sheet() -> DeleteSheet: return DeleteSheet(sqlalchemy_uow_factory)
def get_list_sheets() -> ListSheets: return ListSheets(sqlalchemy_uow_factory)
def get_sheet() -> GetSheet: return GetSheet(sqlalchemy_uow_factory)

def get_create_deck() -> CreateDeck: return CreateDeck(sqlalchemy_uow_factory)
def get_update_deck() -> UpdateDeck: return UpdateDeck(sqlalchemy_uow_factory)
def get_delete_deck() -> DeleteDeck: return DeleteDeck(sqlalchemy_uow_factory)
def get_list_decks() -> ListDecks: return ListDecks(sqlalchemy_uow_factory)
def get_deck() -> GetDeck: return GetDeck(sqlalchemy_uow_factory)
def get_add_slide() -> AddSlide: return AddSlide(sqlalchemy_uow_factory)
def get_update_slide() -> UpdateSlide: return UpdateSlide(sqlalchemy_uow_factory)
def get_remove_slide() -> RemoveSlide: return RemoveSlide(sqlalchemy_uow_factory)

def get_list_trash() -> ListTrash: return ListTrash(sqlalchemy_uow_factory)
def get_restore_trash_item() -> RestoreTrashItem: return RestoreTrashItem(sqlalchemy_uow_factory)
def get_purge_trash_item() -> PurgeTrashItem: return PurgeTrashItem(sqlalchemy_uow_factory)
def get_empty_trash() -> EmptyTrash: return EmptyTrash(sqlalchemy_uow_factory)
