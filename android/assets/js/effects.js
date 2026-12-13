/* 动效层：输入“弹出”、删除“划掉”、行闪烁、按钮涟漪、触感。 */

const FX = {
  reduced() {
    return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  },

  haptic(ms = 8) {
    if (this.reduced()) return;
    try {
      if (navigator.vibrate) navigator.vibrate(ms);
    } catch (err) { /* 忽略 */ }
  },

  layer() {
    return document.getElementById("fx-layer");
  },

  cursorPoint(cm) {
    try {
      const coords = cm.cursorCoords(null, "local");
      return { left: coords.left, top: coords.top, bottom: coords.bottom };
    } catch (err) {
      return null;
    }
  },

  pop(cm) {
    if (this.reduced()) return;
    const point = this.cursorPoint(cm);
    const layer = this.layer();
    if (!point || !layer) return;
    const node = document.createElement("i");
    node.className = "fx-pop";
    node.style.left = point.left + "px";
    node.style.top = point.top + "px";
    layer.appendChild(node);
    setTimeout(() => node.remove(), 420);
  },

  swipe(cm) {
    if (this.reduced()) return;
    const point = this.cursorPoint(cm);
    const layer = this.layer();
    if (!point || !layer) return;
    const node = document.createElement("i");
    node.className = "fx-swipe";
    node.style.left = Math.max(point.left - 10, 0) + "px";
    node.style.top = point.top + 2 + "px";
    layer.appendChild(node);
    setTimeout(() => node.remove(), 340);
  },

  lineFlash(cm, line) {
    if (this.reduced()) return;
    const layer = this.layer();
    if (!layer) return;
    try {
      const coords = cm.charCoords({ line: line, ch: 0 }, "local");
      const node = document.createElement("i");
      node.className = "fx-line";
      node.style.top = coords.top + "px";
      layer.appendChild(node);
      setTimeout(() => node.remove(), 560);
    } catch (err) { /* 忽略 */ }
  },

  ripple(element, event) {
    if (this.reduced()) return;
    const rect = element.getBoundingClientRect();
    const size = Math.max(rect.width, rect.height);
    const node = document.createElement("i");
    node.className = "fx-ripple";
    node.style.width = size + "px";
    node.style.height = size + "px";
    const x = (event && event.clientX ? event.clientX : rect.left + rect.width / 2) - rect.left;
    const y = (event && event.clientY ? event.clientY : rect.top + rect.height / 2) - rect.top;
    node.style.left = x - size / 2 + "px";
    node.style.top = y - size / 2 + "px";
    element.appendChild(node);
    setTimeout(() => node.remove(), 560);
  },

  bindRipples() {
    document.addEventListener("pointerdown", (event) => {
      const target = event.target;
      if (!target || typeof target.closest !== "function") return;
      const button = target.closest(".tool-btn, .icon-btn, .run-btn, .run-fab, .foot-btn, .mini-btn, .nav-btn, .more-row, .tree-row, .problem-row");
      if (!button || button.disabled) return;
      this.ripple(button, event);
      this.haptic(6);
    }, { passive: true });
  },

  flash(chip) {
    if (!chip) return;
    chip.classList.remove("flash");
    void chip.offsetWidth;
    chip.classList.add("flash");
  },
};
