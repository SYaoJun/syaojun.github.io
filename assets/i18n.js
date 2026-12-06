// 站点双语：默认中文，右上角按钮切到英文。
// 文案来源是 _data/i18n.yml（由 assets/i18n-data.js 注入 window.SITE_I18N），
// 长篇正文用 [data-lang-block="zh|en"] 两套并存，靠 html[data-lang] 显示其中一套。
(function () {
  "use strict";

  var STORAGE_KEY = "site-lang";
  var DEFAULT_LANG = "zh";
  var dict = window.SITE_I18N || {};

  function storedLang() {
    try {
      return localStorage.getItem(STORAGE_KEY);
    } catch (e) {
      return null;
    }
  }

  function queryLang() {
    var match = /[?&]lang=(zh|en)\b/.exec(window.location.search);
    return match ? match[1] : null;
  }

  function currentLang() {
    return document.documentElement.getAttribute("data-lang") === "en" ? "en" : DEFAULT_LANG;
  }

  function pick(key, lang) {
    var entry = dict[key];
    if (!entry) {
      return null;
    }
    return entry[lang] || entry[DEFAULT_LANG] || null;
  }

  function applyLang(lang) {
    document.documentElement.setAttribute("data-lang", lang);
    document.documentElement.lang = lang === "en" ? "en" : "zh-CN";

    document.querySelectorAll("[data-i18n]").forEach(function (el) {
      var text = pick(el.getAttribute("data-i18n"), lang);
      if (text !== null) {
        el.textContent = text;
      }
    });

    document.querySelectorAll("[data-i18n-html]").forEach(function (el) {
      var html = pick(el.getAttribute("data-i18n-html"), lang);
      if (html !== null) {
        el.innerHTML = html;
      }
    });

    document.querySelectorAll("[data-i18n-aria]").forEach(function (el) {
      var label = pick(el.getAttribute("data-i18n-aria"), lang);
      if (label !== null) {
        el.setAttribute("aria-label", label);
      }
    });

    var titleEl = document.querySelector("title[data-title-zh]");
    if (titleEl) {
      var zhTitle = titleEl.getAttribute("data-title-zh");
      var enTitle = titleEl.getAttribute("data-title-en") || zhTitle;
      document.title = lang === "en" ? enTitle : zhTitle;
    }

    document.querySelectorAll("[data-lang-toggle]").forEach(function (btn) {
      var label = pick("lang_toggle_label", lang);
      if (label) {
        btn.setAttribute("aria-label", label);
        btn.setAttribute("title", label);
      }
      var textEl = btn.querySelector("[data-lang-toggle-text]");
      if (textEl) {
        var text = pick("lang_toggle_text", lang);
        if (text) {
          textEl.textContent = text;
        }
      }
    });

    document.dispatchEvent(new CustomEvent("langchange", { detail: { lang: lang } }));
  }

  function setLang(lang) {
    try {
      localStorage.setItem(STORAGE_KEY, lang);
    } catch (e) {
      /* 隐私模式下写不进去，本次切换照常生效 */
    }
    applyLang(lang);
  }

  // 本文件在 <head> 里同步执行：先把 data-lang 定下来，避免两套正文同时闪出。
  var initial = queryLang() || storedLang();
  if (initial === "en" || initial === "zh") {
    document.documentElement.setAttribute("data-lang", initial);
    document.documentElement.lang = initial === "en" ? "en" : "zh-CN";
  }

  document.addEventListener("DOMContentLoaded", function () {
    applyLang(currentLang());

    document.querySelectorAll("[data-lang-toggle]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        setLang(currentLang() === "zh" ? "en" : "zh");
      });
    });
  });
})();
