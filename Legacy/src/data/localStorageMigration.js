(() => {
  const KEY = "pmtLocal";
  const required = [
    "id",
    "title",
    "complexity",
    "description",
    "function",
    "purpose1",
    "purpose2",
    "scope",
    "pctm",
    "revenue",
    "capex",
    "opex",
    "capexOwner",
    "initiator",
    "functions",
    "requestedDate",
    "divisions",
    "pmts",
    "productLines",
    "plannedCompletion",
  ];
  window.LocalStorageMigration = {
    inspect() {
      let records = [];
      try {
        records = JSON.parse(localStorage.getItem(KEY) || "[]");
      } catch {
        return { records: [], count: 0, invalid: 1, duplicates: [] };
      }
      if (!Array.isArray(records)) return { records: [], count: 0, invalid: 1, duplicates: [] };
      const seen = new Set();
      const duplicates = [];
      let invalid = 0;
      records.forEach((record, index) => {
        if (
          !record ||
          typeof record !== "object" ||
          required.some(
            (key) =>
              record[key] == null ||
              record[key] === "" ||
              (Array.isArray(record[key]) && !record[key].length),
          )
        )
          invalid += 1;
        const id = String(record?.id || "");
        if (id && seen.has(id)) duplicates.push({ id, index });
        seen.add(id);
      });
      return { records, count: records.length, invalid, duplicates };
    },
    exportBackup() {
      const inspected = this.inspect();
      return new Blob([JSON.stringify(inspected.records, null, 2)], { type: "application/json" });
    },
    async migrate(records) {
      return (
        await window.PMTApiClient.request("/migrations/local-storage", {
          method: "POST",
          body: JSON.stringify({ records }),
        })
      ).body;
    },
    clearAfterConfirmation() {
      localStorage.removeItem(KEY);
    },
  };
})();
