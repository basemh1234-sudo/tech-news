(function () {
  "use strict";

  var LOCALE = "ar-EG-u-nu-latn";
  var state = {
    data: null,
    source: "all",
    query: "",
  };

  var updated = document.querySelector("#updated");
  var chips = document.querySelector("#chips");
  var feed = document.querySelector("#feed");
  var empty = document.querySelector("#empty");
  var error = document.querySelector("#error");
  var warning = document.querySelector("#warning");
  var count = document.querySelector("#count");
  var search = document.querySelector("#q");
  var themeToggle = document.querySelector("#theme-toggle");
  var sourceLinks = document.querySelector("#source-links");

  function safeUrl(value) {
    try {
      var url = new URL(value);
      if (url.protocol === "https:" || url.protocol === "http:") return url.href;
    } catch (err) {
      return "";
    }
    return "";
  }

  function effectiveTheme() {
    return document.documentElement.getAttribute("data-theme") === "dark" ? "dark" : "light";
  }

  function syncThemeButton() {
    var dark = effectiveTheme() === "dark";
    themeToggle.setAttribute(
      "aria-label",
      dark ? "التبديل إلى المظهر الفاتح" : "التبديل إلى المظهر الداكن"
    );
    var meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.setAttribute("content", dark ? "#101412" : "#f3efe6");
  }

  function setTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    try {
      localStorage.setItem("theme", theme);
    } catch (err) {
      /* ignore private-mode storage failures */
    }
    syncThemeButton();
  }

  themeToggle.addEventListener("click", function () {
    setTheme(effectiveTheme() === "dark" ? "light" : "dark");
  });
  syncThemeButton();

  function arabicCount(value, one, two, few, many) {
    if (value === 1) return one;
    if (value === 2) return two;
    if (value >= 3 && value <= 10) return value + " " + few;
    return value + " " + many;
  }

  function formatRelative(iso) {
    var then = new Date(iso);
    if (Number.isNaN(then.getTime())) return "";
    var minutes = Math.round((Date.now() - then.getTime()) / 60000);
    if (minutes < 1) return "الآن";
    if (minutes < 60) return "منذ " + arabicCount(minutes, "دقيقة", "دقيقتين", "دقائق", "دقيقة");
    var hours = Math.round(minutes / 60);
    if (hours < 24) return "منذ " + arabicCount(hours, "ساعة", "ساعتين", "ساعات", "ساعة");
    var days = Math.round(hours / 24);
    if (days < 14) return "منذ " + arabicCount(days, "يوم", "يومين", "أيام", "يومًا");
    return new Intl.DateTimeFormat(LOCALE, { day: "numeric", month: "long", year: "numeric" }).format(then);
  }

  function formatAbsolute(iso) {
    var then = new Date(iso);
    if (Number.isNaN(then.getTime())) return "";
    return new Intl.DateTimeFormat(LOCALE, {
      day: "numeric",
      month: "long",
      year: "numeric",
      hour: "numeric",
      minute: "2-digit",
    }).format(then);
  }

  function itemsLabel(total) {
    if (total === 0) return "لا توجد أخبار";
    if (total === 1) return "خبر واحد";
    if (total === 2) return "خبران";
    if (total >= 3 && total <= 10) return total + " أخبار";
    return total + " خبرًا";
  }

  function sourceLabel(entry) {
    return entry.lang === "ar" ? entry.name_ar || entry.name : entry.name;
  }

  function itemLabel(item) {
    return item.lang === "ar" ? item.source_ar || item.source : item.source;
  }

  function externalIcon() {
    var svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("width", "16");
    svg.setAttribute("height", "16");
    svg.setAttribute("aria-hidden", "true");
    var path = document.createElementNS("http://www.w3.org/2000/svg", "path");
    path.setAttribute("d", "M14 5h5v5M19 5l-9 9");
    var box = document.createElementNS("http://www.w3.org/2000/svg", "path");
    box.setAttribute("d", "M17 13.5V18a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1V8a1 1 0 0 1 1-1h4.5");
    svg.append(path, box);
    return svg;
  }

  function visibleItems() {
    var query = state.query.trim().toLowerCase();
    return state.data.items.filter(function (item) {
      if (state.source !== "all" && item.source_id !== state.source) return false;
      if (!query) return true;
      return (item.title + " " + (item.summary || "")).toLowerCase().indexOf(query) !== -1;
    });
  }

  function renderChips() {
    chips.replaceChildren();
    var counts = { all: state.data.items.length };
    state.data.items.forEach(function (item) {
      counts[item.source_id] = (counts[item.source_id] || 0) + 1;
    });
    var options = [{ id: "all", label: "الكل", count: counts.all }].concat(
      state.data.sources
        .filter(function (source) { return counts[source.id]; })
        .map(function (source) {
          return { id: source.id, label: sourceLabel(source), count: counts[source.id] };
        })
    );
    options.forEach(function (option) {
      var button = document.createElement("button");
      button.type = "button";
      button.className = "chip";
      button.dataset.source = option.id;
      button.setAttribute("aria-pressed", option.id === state.source ? "true" : "false");
      var label = document.createElement("span");
      label.textContent = option.label;
      var total = document.createElement("span");
      total.className = "n";
      total.textContent = String(option.count);
      button.append(label, total);
      button.addEventListener("click", function () {
        state.source = option.id;
        render();
      });
      chips.append(button);
    });
  }

  function renderCard(item, lead) {
    var article = document.createElement("article");
    article.className = lead ? "card lead" : "card";
    article.dataset.source = item.source_id;

    var meta = document.createElement("div");
    meta.className = "meta";
    var source = document.createElement("span");
    source.className = "source";
    var dot = document.createElement("span");
    dot.className = "dot";
    dot.setAttribute("aria-hidden", "true");
    var sourceName = document.createElement("span");
    sourceName.textContent = itemLabel(item);
    source.append(dot, sourceName);

    var time = document.createElement("time");
    time.dateTime = item.published_at;
    time.textContent = formatRelative(item.published_at);
    time.title = formatAbsolute(item.published_at);
    meta.append(source, time);

    var heading = document.createElement("h2");
    heading.dir = "auto";
    heading.lang = item.lang === "ar" ? "ar" : "en";
    var titleLink = document.createElement("a");
    titleLink.href = safeUrl(item.url);
    titleLink.target = "_blank";
    titleLink.rel = "noopener noreferrer";
    titleLink.dir = "auto";
    titleLink.textContent = item.title;
    heading.append(titleLink);

    article.append(meta, heading);

    if (item.summary) {
      var summary = document.createElement("p");
      summary.className = "summary";
      summary.dir = "auto";
      summary.lang = heading.lang;
      summary.textContent = item.summary;
      article.append(summary);
    }

    var more = document.createElement("a");
    more.className = "read";
    more.href = titleLink.href;
    more.target = "_blank";
    more.rel = "noopener noreferrer";
    more.append(document.createTextNode("اقرأ المقال"));
    more.append(externalIcon());
    var hint = document.createElement("span");
    hint.className = "visually-hidden";
    hint.textContent = " (يفتح في نافذة جديدة)";
    more.append(hint);
    article.append(more);
    return article;
  }

  function renderFooter() {
    sourceLinks.replaceChildren();
    var label = document.createElement("span");
    label.textContent = "المصادر: ";
    sourceLinks.append(label);
    var linked = 0;
    state.data.sources.forEach(function (source) {
      var href = safeUrl(source.site);
      if (!href) return;
      if (linked) sourceLinks.append(document.createTextNode(" · "));
      var anchor = document.createElement("a");
      anchor.href = href;
      anchor.target = "_blank";
      anchor.rel = "noopener noreferrer";
      anchor.textContent = sourceLabel(source);
      sourceLinks.append(anchor);
      linked += 1;
    });
  }

  function renderWarning() {
    var failed = state.data.sources.filter(function (source) { return !source.ok; });
    if (!failed.length) {
      warning.hidden = true;
      warning.textContent = "";
      return;
    }
    warning.hidden = false;
    warning.textContent = "تعذّر تحديث بعض المصادر في آخر جلب: " +
      failed.map(sourceLabel).join("، ") +
      ". بقية الأخبار ظاهرة.";
  }

  function render() {
    var home = state.source === "all" && !state.query.trim();
    var items = visibleItems();
    renderChips();
    renderWarning();
    count.textContent = itemsLabel(items.length);
    feed.classList.toggle("is-home", home);
    feed.replaceChildren();
    items.forEach(function (item, index) {
      if (!safeUrl(item.url) || !item.title) return;
      feed.append(renderCard(item, home && index === 0));
    });
    empty.hidden = items.length !== 0;
    var stamp = formatAbsolute(state.data.generated_at);
    var relative = formatRelative(state.data.generated_at);
    updated.textContent = stamp
      ? "آخر تحديث " + (relative ? relative + " · " : "") + stamp
      : "";
  }

  function showError() {
    updated.textContent = "";
    count.textContent = "";
    error.hidden = false;
    if (location.protocol === "file:") {
      error.textContent = "المتصفح يمنع قراءة news.json عند فتح الملف مباشرة. من مجلد المشروع شغّل: python3 -m http.server ثم افتح http://127.0.0.1:8000";
    } else {
      error.textContent = "تعذّر تحميل الأخبار. تأكد أن ملف news.json موجود بجانب الصفحة، ثم أعد المحاولة.";
    }
  }

  search.addEventListener("input", function () {
    state.query = search.value;
    if (state.data) render();
  });

  fetch("news.json", { cache: "no-cache" })
    .then(function (response) {
      if (!response.ok) throw new Error(String(response.status));
      return response.json();
    })
    .then(function (data) {
      if (!data || !Array.isArray(data.items) || !Array.isArray(data.sources)) {
        throw new Error("invalid news file");
      }
      state.data = data;
      renderFooter();
      render();
    })
    .catch(showError);
})();
