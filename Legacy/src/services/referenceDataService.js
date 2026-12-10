(() => {
  const api = window.PMTApiClient;
  const get = async (name) => (await api.request(`/reference-data/${name}`)).body;
  window.ReferenceDataService = {
    getPurposeClassifications: () => get("purposes"),
    getLifecycleStages: () => get("lifecycle-stages"),
    getFunctions: () => get("functions"),
    getComplexities: () => get("complexities"),
    getCapexOwners: () => get("capex-owners"),
    getPriorityStatuses: () => get("priority-statuses"),
    getActivityStatuses: () => get("activity-statuses"),
    getPMTs: () => get("pmts"),
  };
})();
