(() => {
  class ProblemDetailsError extends Error {
    constructor(problem, status) {
      super(problem.detail || problem.title || `Request failed (${status})`);
      this.name = "ProblemDetailsError";
      this.status = status;
      this.problem = problem;
    }
  }

  const client = {
    role: "User",
    async request(path, options = {}) {
      const response = await fetch(`${window.PMT_CONFIG.apiBaseUrl}${path}`, {
        ...options,
        headers: {
          "Content-Type": "application/json",
          [window.PMT_CONFIG.developmentRoleHeader]: this.role,
          ...(options.headers || {}),
        },
      });
      if (response.status === 204) return null;
      const body = await response.json().catch(() => ({}));
      if (!response.ok) throw new ProblemDetailsError(body, response.status);
      return { body, etag: response.headers.get("ETag") };
    },
    query(values = {}) {
      const query = new URLSearchParams(values);
      return query.size ? `?${query}` : "";
    },
  };

  window.PMTApiClient = client;
  window.ProblemDetailsError = ProblemDetailsError;
})();
