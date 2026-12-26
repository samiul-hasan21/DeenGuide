const APP = window.DeenGuideApp,
  $ = (sel) => document.querySelector(sel),
  ls = {
    get(key, d) {
      try {
        return JSON.parse(localStorage.getItem(key)) ?? d;
      } catch {
        return d;
      }
    },
    set(key, v) {
      try {
        localStorage.setItem(key, JSON.stringify(v));
      } catch {
        toast('Device storage full. Changes could not be saved.');
      }
    },
  };
