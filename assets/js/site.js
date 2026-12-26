/* Site behaviour: colour scheme, navigation, animated hero field,
   publication filtering. Everything degrades to a usable static page
   if this file fails to load. */
(function () {
  "use strict";

  var reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* ------------------------------------------------------------ theme --- */

  var root = document.documentElement;
  var toggle = document.querySelector("[data-theme-toggle]");

  function currentTheme() {
    var set = root.getAttribute("data-theme");
    if (set) return set;
    return window.matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark";
  }

  if (toggle) {
    toggle.addEventListener("click", function () {
      var next = currentTheme() === "dark" ? "light" : "dark";
      root.setAttribute("data-theme", next);
      try { localStorage.setItem("kaq-theme", next); } catch (e) {}
      toggle.setAttribute("aria-label", "Switch to " + (next === "dark" ? "light" : "dark") + " mode");
    });
  }

  /* -------------------------------------------------------- navigation --- */

  var navToggle = document.querySelector("[data-nav-toggle]");
  var nav = document.querySelector(".site-nav");

  if (navToggle && nav) {
    navToggle.addEventListener("click", function () {
      var open = nav.classList.toggle("is-open");
      navToggle.setAttribute("aria-expanded", String(open));
    });
    nav.addEventListener("click", function (event) {
      if (event.target.closest("a")) {
        nav.classList.remove("is-open");
        navToggle.setAttribute("aria-expanded", "false");
      }
    });
  }

  var header = document.querySelector("[data-header]");
  if (header) {
    var onScroll = function () { header.classList.toggle("is-stuck", window.scrollY > 8); };
    window.addEventListener("scroll", onScroll, { passive: true });
    onScroll();
  }

  /* --------------------------------------------- hero isobar animation --- */

  var canvas = document.querySelector("[data-isobars]");
  if (canvas && !reduceMotion) {
    var ctx = canvas.getContext("2d");
    var width = 0, height = 0, dpr = 1;
    var LINES = 26;

    var resize = function () {
      dpr = Math.min(window.devicePixelRatio || 1, 2);
      width = canvas.clientWidth;
      height = canvas.clientHeight;
      canvas.width = Math.floor(width * dpr);
      canvas.height = Math.floor(height * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    };

    // Streamlines over a slowly drifting pressure field: a nod to the
    // subtropical-high indices this site's research is built on.
    var draw = function (time) {
      var t = time * 0.00006;
      ctx.clearRect(0, 0, width, height);
      var light = root.getAttribute("data-theme") === "light" ||
        (!root.getAttribute("data-theme") && window.matchMedia("(prefers-color-scheme: light)").matches);

      for (var i = 0; i < LINES; i++) {
        var ratio = i / (LINES - 1);
        var baseY = height * (0.06 + ratio * 0.95);
        var amp = height * (0.035 + 0.05 * Math.sin(ratio * Math.PI));
        var hue = 168 + ratio * 92;                       // teal -> violet
        var alpha = (light ? 0.16 : 0.24) * (0.35 + 0.65 * Math.sin(ratio * Math.PI));

        ctx.beginPath();
        for (var x = -20; x <= width + 20; x += 12) {
          var u = x / Math.max(width, 1);
          var y = baseY
            + amp * Math.sin(u * 4.1 + t * 1.7 + ratio * 3.4)
            + amp * 0.55 * Math.sin(u * 9.3 - t * 2.3 + ratio * 1.6)
            + amp * 0.3 * Math.cos(u * 2.2 + t * 0.9);
          if (x === -20) ctx.moveTo(x, y); else ctx.lineTo(x, y);
        }
        ctx.strokeStyle = "hsla(" + hue + ", 78%, " + (light ? 42 : 66) + "%, " + alpha + ")";
        ctx.lineWidth = 1.1;
        ctx.stroke();
      }
      frame = requestAnimationFrame(draw);
    };

    var frame = null;
    resize();
    window.addEventListener("resize", resize);
    frame = requestAnimationFrame(draw);

    // Stop burning frames when the tab is in the background.
    document.addEventListener("visibilitychange", function () {
      if (document.hidden) {
        if (frame) cancelAnimationFrame(frame);
        frame = null;
      } else if (!frame) {
        frame = requestAnimationFrame(draw);
      }
    });
  }

  /* -------------------------------------------------------- blog tags --- */

  var tagBar = document.querySelector("[data-tag-bar]");
  var postGrid = document.querySelector("[data-post-grid]");

  if (tagBar && postGrid) {
    var cards = Array.prototype.slice.call(postGrid.querySelectorAll(".post-card"));
    var postEmpty = document.querySelector("[data-post-empty]");

    tagBar.addEventListener("click", function (event) {
      var button = event.target.closest(".tag-pill");
      if (!button) return;

      tagBar.querySelectorAll(".tag-pill").forEach(function (pill) {
        pill.classList.toggle("is-active", pill === button);
      });

      var tag = button.getAttribute("data-tag");
      var shown = 0;
      cards.forEach(function (card) {
        var match = !tag || (" " + card.dataset.tags + " ").indexOf(" " + tag + " ") !== -1;
        card.hidden = !match;
        if (match) shown++;
      });
      if (postEmpty) postEmpty.hidden = shown !== 0;
    });
  }

  /* ------------------------------------------------ publication filter --- */

  var controls = document.querySelector("[data-pub-controls]");
  var list = document.querySelector("[data-pub-list]");

  if (controls && list) {
    var items = Array.prototype.slice.call(list.querySelectorAll(".pub"));
    var search = controls.querySelector("[data-pub-search]");
    var yearSelect = controls.querySelector("[data-pub-year]");
    var sortSelect = controls.querySelector("[data-pub-sort]");
    var firstOnly = controls.querySelector('[data-pub-filter="first"]');
    var showReview = controls.querySelector('[data-pub-filter="review"]');
    var countEl = controls.querySelector("[data-pub-count]");
    var emptyEl = document.querySelector("[data-pub-empty]");
    var resetBtn = document.querySelector("[data-pub-reset]");
    var topicBar = document.querySelector("[data-pub-topics]");
    var activeTopic = "";

    controls.addEventListener("submit", function (e) { e.preventDefault(); });

    var apply = function () {
      var query = (search.value || "").trim().toLowerCase();
      var year = yearSelect.value;
      var visible = 0;

      items.forEach(function (item) {
        var ok = true;
        if (query && item.dataset.search.indexOf(query) === -1) ok = false;
        if (ok && year && item.dataset.year !== year) ok = false;
        if (ok && firstOnly.checked && item.dataset.first !== "true") ok = false;
        if (ok && showReview && !showReview.checked && item.dataset.status === "under_review") ok = false;
        if (ok && activeTopic && (item.dataset.topics || "").indexOf("|" + activeTopic + "|") === -1) ok = false;
        item.hidden = !ok;
        if (ok) visible++;
      });

      if (countEl) {
        countEl.textContent = visible === items.length
          ? "Showing all " + items.length + " entries"
          : "Showing " + visible + " of " + items.length + " entries";
      }
      if (emptyEl) emptyEl.hidden = visible !== 0;
    };

    var sort = function () {
      var mode = sortSelect.value;
      var sorted = items.slice().sort(function (a, b) {
        if (mode === "citations") {
          var diff = Number(b.dataset.citations) - Number(a.dataset.citations);
          if (diff !== 0) return diff;
        }
        return Number(b.dataset.year) - Number(a.dataset.year);
      });
      sorted.forEach(function (item) { list.appendChild(item); });
    };

    [search, yearSelect, firstOnly, showReview].forEach(function (el) {
      if (!el) return;                       // the review toggle is absent when nothing is under review
      el.addEventListener("input", apply);
      el.addEventListener("change", apply);
    });
    sortSelect.addEventListener("change", function () { sort(); apply(); });

    if (resetBtn) {
      resetBtn.addEventListener("click", function () {
        search.value = "";
        yearSelect.value = "";
        firstOnly.checked = false;
        if (showReview) showReview.checked = true;
        sortSelect.value = "year";
        activeTopic = "";
        if (topicBar) {
          topicBar.querySelectorAll(".tag-pill").forEach(function (pill) {
            pill.classList.toggle("is-active", pill.getAttribute("data-topic") === "");
          });
        }
        sort();
        apply();
      });
    }

    if (topicBar) {
      topicBar.addEventListener("click", function (event) {
        var button = event.target.closest(".tag-pill");
        if (!button) return;
        activeTopic = (button.getAttribute("data-topic") || "").toLowerCase();
        topicBar.querySelectorAll(".tag-pill").forEach(function (pill) {
          pill.classList.toggle("is-active", pill === button);
        });
        apply();
      });
    }

    apply();
  }

  /* ---------------------------------------------------------- copy / cite --- */

  function copyText(text, button) {
    var done = function () {
      if (!button) return;
      var previous = button.getAttribute("data-label") || button.textContent;
      button.setAttribute("data-label", previous);
      button.textContent = "Copied";
      window.setTimeout(function () { button.textContent = previous; }, 1600);
    };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(done).catch(function () {
        fallbackCopy(text);
        done();
      });
    } else {
      fallbackCopy(text);
      done();
    }
  }

  function fallbackCopy(text) {
    var area = document.createElement("textarea");
    area.value = text;
    area.setAttribute("readonly", "");
    area.style.position = "fixed";
    area.style.left = "-9999px";
    document.body.appendChild(area);
    area.select();
    try { document.execCommand("copy"); } catch (e) {}
    document.body.removeChild(area);
  }

  document.querySelectorAll("[data-copy-bio]").forEach(function (button) {
    button.addEventListener("click", function () {
      var target = document.getElementById(button.getAttribute("data-copy-bio"));
      if (target) copyText(target.textContent.trim(), button);
    });
  });

  function bibEscape(value) {
    return String(value || "").replace(/[{}]/g, "");
  }

  function namedAuthors(authors) {
    return (authors || []).filter(function (name) {
      return name && name !== "…" && name !== "et al.";
    });
  }

  function bibtexFor(pub) {
    var typeMap = { article: "article", comment: "article", preprint: "misc", report: "techreport" };
    var kind = typeMap[pub.type] || "misc";
    var key = String(pub.id || "item").replace(/[^A-Za-z0-9]+/g, "");
    var authors = namedAuthors(pub.authors).join(" and ");
    var lines = ["@" + kind + "{" + key + ","];
    if (authors) lines.push("  author = {" + bibEscape(authors) + "},");
    if (pub.title) lines.push("  title = {" + bibEscape(pub.title) + "},");
    if (pub.venue) {
      var field = kind === "article" ? "journal" : (kind === "techreport" ? "institution" : "howpublished");
      lines.push("  " + field + " = {" + bibEscape(pub.venue) + "},");
    }
    if (pub.year) lines.push("  year = {" + pub.year + "},");
    if (pub.doi) lines.push("  doi = {" + bibEscape(pub.doi) + "},");
    if (pub.url) lines.push("  url = {" + bibEscape(pub.url) + "},");
    lines.push("}");
    return lines.join("\n");
  }

  function plainCite(pub) {
    var authors = namedAuthors(pub.authors).join(", ");
    var parts = [];
    if (authors) parts.push(authors);
    if (pub.year) parts.push("(" + pub.year + ")");
    if (pub.title) parts.push(pub.title + ".");
    if (pub.venue) parts.push(pub.venue + ".");
    if (pub.doi) parts.push("https://doi.org/" + pub.doi);
    else if (pub.url) parts.push(pub.url);
    return parts.join(" ");
  }

  function citationFor(pub) {
    if (!pub.doi || !pub.venue) return plainCite(pub) + "\n\n" + bibtexFor(pub);
    return bibtexFor(pub);
  }

  document.querySelectorAll(".pub").forEach(function (item) {
    var citeBtn = item.querySelector("[data-pub-cite]");
    var panel = item.querySelector("[data-cite-panel]");
    var textEl = item.querySelector("[data-cite-text]");
    var copyBtn = item.querySelector("[data-cite-copy]");
    var downloadBtn = item.querySelector("[data-cite-download]");
    var recordEl = item.querySelector("[data-pub-record]");
    if (!citeBtn || !panel || !textEl || !recordEl) return;

    var pub;
    try { pub = JSON.parse(recordEl.textContent); } catch (e) { return; }
    var citation = citationFor(pub);
    var bib = bibtexFor(pub);

    citeBtn.addEventListener("click", function () {
      var open = panel.hidden;
      panel.hidden = !open;
      if (open) {
        textEl.textContent = citation;
        copyText(citation, citeBtn);
      }
    });
    if (copyBtn) {
      copyBtn.addEventListener("click", function () { copyText(citation, copyBtn); });
    }
    if (downloadBtn) {
      downloadBtn.addEventListener("click", function () {
        var blob = new Blob([bib + "\n"], { type: "application/x-bibtex" });
        var url = URL.createObjectURL(blob);
        var link = document.createElement("a");
        link.href = url;
        link.download = (pub.id || "citation") + ".bib";
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
        URL.revokeObjectURL(url);
      });
    }
  });
})();
