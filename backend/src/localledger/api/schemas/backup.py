from localledger.api.schemas.common import ApiModel


class BackupInfoOut(ApiModel):
    #: Whether the frontend should offer a download instead of saving on this device.
    download: bool


class BackupOut(ApiModel):
    #: Where the backup was written; ``None`` if the save dialog was cancelled.
    path: str | None


class RestoreOut(ApiModel):
    transaction_count: int
    #: Copy of the data before the restore.
    safety_copy: str
