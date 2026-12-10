(() => {
  const api = window.PMTApiClient;
  const base = "/maintenance-activities";
  const encodeId = (id) => encodeURIComponent(id);
  const headersFor = (version) => ({ "If-Match": `"${version}"` });

  window.MaintenanceActivityService = {
    async listActivities(query = {}) {
      const all = [];
      let page = 1;
      let total = Infinity;
      while (all.length < total) {
        const { body } = await api.request(
          `${base}${api.query({ ...query, page, pageSize: 200 })}`,
        );
        all.push(...body.items);
        total = body.total;
        page += 1;
      }
      return all;
    },
    async getActivity(id) {
      return (await api.request(`${base}/${encodeId(id)}`)).body;
    },
    async createActivity(activity) {
      return (await api.request(base, { method: "POST", body: JSON.stringify(activity) })).body;
    },
    async updateActivity(id, patch, concurrencyToken) {
      return (
        await api.request(`${base}/${encodeId(id)}`, {
          method: "PATCH",
          headers: headersFor(concurrencyToken),
          body: JSON.stringify(patch),
        })
      ).body;
    },
    async deleteActivity(id, concurrencyToken) {
      return api.request(`${base}/${encodeId(id)}`, {
        method: "DELETE",
        headers: headersFor(concurrencyToken),
      });
    },
    async transitionLifecycle(id, targetLifecycle, concurrencyToken) {
      return (
        await api.request(`${base}/${encodeId(id)}/lifecycle-transitions`, {
          method: "POST",
          headers: headersFor(concurrencyToken),
          body: JSON.stringify({ targetLifecycle }),
        })
      ).body;
    },
    async setPriorityDecision(id, decision, concurrencyToken, comment = "") {
      return (
        await api.request(`${base}/${encodeId(id)}/priority-decisions`, {
          method: "POST",
          headers: headersFor(concurrencyToken),
          body: JSON.stringify({ decision, comment }),
        })
      ).body;
    },
    async compareActivities(ids) {
      return Promise.all(ids.map((id) => (id ? this.getActivity(id) : null)));
    },
    async getActivityHistory(id) {
      return (await api.request(`${base}/${encodeId(id)}/history`)).body;
    },
  };
})();
