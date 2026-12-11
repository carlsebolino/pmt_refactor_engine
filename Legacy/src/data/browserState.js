(() => {
  const ANALYSES_KEY = "pmtWhereUsedAnalyses";
  window.BrowserState = {
    getTheme() {
      return sessionStorage.getItem("pmtTheme") || "light";
    },
    setTheme(theme) {
      sessionStorage.setItem("pmtTheme", theme);
    },
    getAnalyses() {
      return JSON.parse(sessionStorage.getItem(ANALYSES_KEY) || "[]");
    },
    saveAnalysis(analysis) {
      const current = this.getAnalyses().filter(
        (item) => item.id.toLowerCase() !== analysis.id.toLowerCase(),
      );
      current.unshift(analysis);
      sessionStorage.setItem(ANALYSES_KEY, JSON.stringify(current));
    },
  };
})();
