/*
  Keeps the new conversation draft in this browser (SCRUM-128, work plan: "draft state kept in
  the browser for the initial demo"). Nothing is sent to the server.

  The draft is saved under a key that includes the signed-in user's id, so a second account on
  the same browser does not get it in its message box. The text stays in localStorage, even after
  logout, until the box is emptied. If storage is blocked (private mode, full quota) the box still
  works; the text just is not kept.
*/
(function () {
  "use strict";

  var box = document.querySelector("textarea[data-draft-key]");
  if (!box) {
    return;
  }
  var key = box.getAttribute("data-draft-key");

  function read() {
    try {
      return window.localStorage.getItem(key);
    } catch (error) {
      return null;
    }
  }

  function write(text) {
    try {
      if (text.trim() === "") {
        window.localStorage.removeItem(key);
      } else {
        window.localStorage.setItem(key, text);
      }
    } catch (error) {
      // Storage unavailable: keep working without saving.
    }
  }

  var saved = read();
  if (saved !== null && box.value === "") {
    box.value = saved;
  }

  box.addEventListener("input", function () {
    write(box.value);
  });
})();
