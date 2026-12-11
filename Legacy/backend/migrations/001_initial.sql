CREATE TABLE IF NOT EXISTS MaintenanceActivities (
    Id TEXT PRIMARY KEY,
    Title TEXT NOT NULL CHECK (length(trim(Title)) > 0),
    Description TEXT NOT NULL DEFAULT '',
    Complexity TEXT NOT NULL DEFAULT '',
    Lifecycle TEXT NOT NULL DEFAULT 'IL1' CHECK (Lifecycle IN ('IL1','IL2','IL3','IL4','IL5')),
    PrioritizationStatus TEXT NOT NULL DEFAULT 'Backlog' CHECK (PrioritizationStatus IN ('Backlog','Prioritized','Rejected')),
    ActivityStatus TEXT NOT NULL DEFAULT 'Not started',
    PurposeLevel1 TEXT NOT NULL DEFAULT '',
    PurposeLevel2 TEXT NOT NULL DEFAULT '',
    InitiatingFunction TEXT NOT NULL DEFAULT '',
    FunctionalToolLink TEXT NOT NULL DEFAULT '',
    Scope TEXT NOT NULL DEFAULT '',
    EstimatedSavingRunrate REAL,
    PctmImpacted REAL,
    RevenueImpacted REAL,
    Capex REAL,
    Opex REAL,
    CostOfHours REAL,
    CapexOwner TEXT NOT NULL DEFAULT '',
    ActivityInitiator TEXT NOT NULL DEFAULT '',
    ActivityDriver TEXT NOT NULL DEFAULT '',
    RequestedCompletionDate TEXT NOT NULL DEFAULT '',
    PlannedStartDate TEXT NOT NULL DEFAULT '',
    PlannedCompletionDate TEXT NOT NULL DEFAULT '',
    FinancialImpactDate TEXT NOT NULL DEFAULT '',
    StatusComments TEXT NOT NULL DEFAULT '',
    FinanceApproval TEXT NOT NULL DEFAULT '',
    AttachmentMetadata TEXT NOT NULL DEFAULT '',
    ResponsiblePMT TEXT NOT NULL DEFAULT '',
    CreatedAtUtc TEXT NOT NULL,
    CreatedBy TEXT NOT NULL,
    UpdatedAtUtc TEXT NOT NULL,
    UpdatedBy TEXT NOT NULL,
    Version INTEGER NOT NULL DEFAULT 1 CHECK (Version >= 1),
    Source TEXT NOT NULL CHECK (Source IN ('Local','LegacyExcel')),
    IsLegacy INTEGER NOT NULL DEFAULT 0 CHECK (IsLegacy IN (0,1)),
    IsDeleted INTEGER NOT NULL DEFAULT 0 CHECK (IsDeleted IN (0,1)),
    LegacyImportId INTEGER REFERENCES LegacyImports(Id),
    LegacyRowNumber INTEGER,
    CHECK (IsLegacy = 0 OR Source = 'LegacyExcel')
);

CREATE TABLE IF NOT EXISTS MaintenanceActivityProductNumbers (
    MaintenanceActivityId TEXT NOT NULL REFERENCES MaintenanceActivities(Id) ON DELETE CASCADE,
    ProductNumber TEXT NOT NULL CHECK (length(trim(ProductNumber)) > 0),
    PRIMARY KEY (MaintenanceActivityId, ProductNumber)
);
CREATE TABLE IF NOT EXISTS MaintenanceActivityFunctions (
    MaintenanceActivityId TEXT NOT NULL REFERENCES MaintenanceActivities(Id) ON DELETE CASCADE,
    FunctionName TEXT NOT NULL CHECK (length(trim(FunctionName)) > 0),
    PRIMARY KEY (MaintenanceActivityId, FunctionName)
);
CREATE TABLE IF NOT EXISTS MaintenanceActivityDivisions (
    MaintenanceActivityId TEXT NOT NULL REFERENCES MaintenanceActivities(Id) ON DELETE CASCADE,
    DivisionName TEXT NOT NULL CHECK (length(trim(DivisionName)) > 0),
    PRIMARY KEY (MaintenanceActivityId, DivisionName)
);
CREATE TABLE IF NOT EXISTS MaintenanceActivityPmts (
    MaintenanceActivityId TEXT NOT NULL REFERENCES MaintenanceActivities(Id) ON DELETE CASCADE,
    PmtName TEXT NOT NULL CHECK (length(trim(PmtName)) > 0),
    PRIMARY KEY (MaintenanceActivityId, PmtName)
);
CREATE TABLE IF NOT EXISTS MaintenanceActivityProductLines (
    MaintenanceActivityId TEXT NOT NULL REFERENCES MaintenanceActivities(Id) ON DELETE CASCADE,
    ProductLine TEXT NOT NULL CHECK (length(trim(ProductLine)) > 0),
    PRIMARY KEY (MaintenanceActivityId, ProductLine)
);
CREATE TABLE IF NOT EXISTS MaintenanceActivityPeopleRoles (
    Id INTEGER PRIMARY KEY AUTOINCREMENT,
    MaintenanceActivityId TEXT NOT NULL REFERENCES MaintenanceActivities(Id) ON DELETE CASCADE,
    PersonName TEXT NOT NULL DEFAULT '',
    RoleName TEXT NOT NULL DEFAULT '',
    UNIQUE (MaintenanceActivityId, PersonName, RoleName)
);
CREATE TABLE IF NOT EXISTS MaintenanceActivityResources (
    Id INTEGER PRIMARY KEY AUTOINCREMENT,
    MaintenanceActivityId TEXT NOT NULL REFERENCES MaintenanceActivities(Id) ON DELETE CASCADE,
    ResourceType TEXT NOT NULL DEFAULT '',
    Description TEXT NOT NULL DEFAULT '',
    Quantity REAL,
    Unit TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS MaintenanceActivityAttachments (
    Id TEXT PRIMARY KEY,
    MaintenanceActivityId TEXT NOT NULL REFERENCES MaintenanceActivities(Id) ON DELETE CASCADE,
    FileName TEXT NOT NULL,
    ContentType TEXT NOT NULL DEFAULT '',
    FileReference TEXT NOT NULL DEFAULT '',
    IsBusinessCase INTEGER NOT NULL DEFAULT 0 CHECK (IsBusinessCase IN (0,1)),
    CreatedAtUtc TEXT NOT NULL,
    CreatedBy TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS MaintenanceActivityLifecycleHistory (
    Id INTEGER PRIMARY KEY AUTOINCREMENT,
    MaintenanceActivityId TEXT NOT NULL REFERENCES MaintenanceActivities(Id),
    FromLifecycle TEXT NOT NULL,
    ToLifecycle TEXT NOT NULL,
    ChangedAtUtc TEXT NOT NULL,
    ChangedBy TEXT NOT NULL,
    Version INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS MaintenanceActivityPriorityHistory (
    Id INTEGER PRIMARY KEY AUTOINCREMENT,
    MaintenanceActivityId TEXT NOT NULL REFERENCES MaintenanceActivities(Id),
    PrioritizationStatus TEXT NOT NULL,
    Decision TEXT NOT NULL,
    Comment TEXT NOT NULL DEFAULT '',
    DecidedAtUtc TEXT NOT NULL,
    DecidedBy TEXT NOT NULL,
    Version INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS MaintenanceActivityReferenceSnapshots (
    Id INTEGER PRIMARY KEY AUTOINCREMENT,
    MaintenanceActivityId TEXT NOT NULL REFERENCES MaintenanceActivities(Id) ON DELETE CASCADE,
    ReferenceType TEXT NOT NULL,
    ReferenceKey TEXT NOT NULL,
    DisplayName TEXT NOT NULL,
    CapturedAtUtc TEXT NOT NULL,
    UNIQUE (MaintenanceActivityId, ReferenceType, ReferenceKey)
);
CREATE TABLE IF NOT EXISTS LegacyImports (
    Id INTEGER PRIMARY KEY AUTOINCREMENT,
    SourceFileName TEXT NOT NULL,
    StartedAtUtc TEXT NOT NULL,
    CompletedAtUtc TEXT,
    RowCount INTEGER NOT NULL DEFAULT 0,
    ImportedCount INTEGER NOT NULL DEFAULT 0,
    SkippedCount INTEGER NOT NULL DEFAULT 0,
    FailedCount INTEGER NOT NULL DEFAULT 0,
    Status TEXT NOT NULL DEFAULT 'Running',
    InitiatedBy TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS LegacyImportRows (
    Id INTEGER PRIMARY KEY AUTOINCREMENT,
    LegacyImportId INTEGER NOT NULL REFERENCES LegacyImports(Id) ON DELETE CASCADE,
    RowNumber INTEGER NOT NULL,
    ActivityId TEXT NOT NULL DEFAULT '',
    Outcome TEXT NOT NULL,
    Error TEXT NOT NULL DEFAULT '',
    RawDataJson TEXT NOT NULL DEFAULT '{}',
    UNIQUE (LegacyImportId, RowNumber)
);
CREATE TABLE IF NOT EXISTS LocalStorageMigrations (
    MigrationId TEXT PRIMARY KEY,
    StartedAtUtc TEXT NOT NULL,
    CompletedAtUtc TEXT NOT NULL,
    InitiatedBy TEXT NOT NULL,
    RowCount INTEGER NOT NULL,
    ImportedCount INTEGER NOT NULL,
    SkippedCount INTEGER NOT NULL,
    FailedCount INTEGER NOT NULL,
    ResultsJson TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS SchemaMigrations (
    MigrationId TEXT PRIMARY KEY,
    AppliedAtUtc TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS IX_MaintenanceActivities_Lifecycle ON MaintenanceActivities(Lifecycle) WHERE IsDeleted = 0;
CREATE INDEX IF NOT EXISTS IX_MaintenanceActivities_Priority ON MaintenanceActivities(PrioritizationStatus) WHERE IsDeleted = 0;
CREATE INDEX IF NOT EXISTS IX_MaintenanceActivities_Updated ON MaintenanceActivities(UpdatedAtUtc DESC);
CREATE INDEX IF NOT EXISTS IX_MaintenanceActivities_SourceLegacy ON MaintenanceActivities(Source, IsLegacy);
CREATE INDEX IF NOT EXISTS IX_ProductNumbers_Number ON MaintenanceActivityProductNumbers(ProductNumber, MaintenanceActivityId);
CREATE INDEX IF NOT EXISTS IX_LifecycleHistory_ActivityTime ON MaintenanceActivityLifecycleHistory(MaintenanceActivityId, ChangedAtUtc);
CREATE INDEX IF NOT EXISTS IX_PriorityHistory_ActivityTime ON MaintenanceActivityPriorityHistory(MaintenanceActivityId, DecidedAtUtc);
