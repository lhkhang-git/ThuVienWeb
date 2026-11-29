document.addEventListener("DOMContentLoaded", function () {
  // Bật/tắt hiển thị mật khẩu cho các ô input password
  document.querySelectorAll("[data-password-toggle]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var targetId = btn.getAttribute("data-password-toggle");
      var input = document.getElementById(targetId);
      if (!input) return;

      var showing = input.type === "text";
      input.type = showing ? "password" : "text";
      btn.setAttribute("aria-pressed", showing ? "false" : "true");
      btn.textContent = showing ? "Hiện" : "Ẩn";
    });
  });

  // Thu gọn / mở rộng thanh điều hướng dọc (chế độ icon-rail trên desktop)
  var appShell = document.getElementById("appShell");
  var sidebarToggle = document.querySelector("[data-sidebar-toggle]");
  if (appShell && sidebarToggle) {
    var syncToggleState = function () {
      var collapsed = appShell.classList.contains("is-collapsed");
      sidebarToggle.setAttribute("aria-expanded", collapsed ? "false" : "true");
      sidebarToggle.setAttribute(
        "aria-label",
        collapsed ? "Mở rộng thanh điều hướng" : "Thu gọn thanh điều hướng"
      );
    };

    syncToggleState();
    sidebarToggle.addEventListener("click", function () {
      appShell.classList.toggle("is-collapsed");
      syncToggleState();
      try {
        localStorage.setItem(
          "thuvien_sidebar_collapsed",
          appShell.classList.contains("is-collapsed") ? "1" : "0"
        );
      } catch (e) {}
    });
  }

  // Đồng bộ theme Bootstrap khi hệ điều hành thay đổi sáng/tối
  if (window.matchMedia) {
    var mq = window.matchMedia("(prefers-color-scheme: dark)");
    var applyTheme = function (isDark) {
      document.documentElement.setAttribute("data-bs-theme", isDark ? "dark" : "light");
    };
    applyTheme(mq.matches);
    mq.addEventListener("change", function (e) {
      applyTheme(e.matches);
    });
  }

  // Biểu mẫu trả sách 2 bước theo ngữ cảnh & giới hạn điểm trừ theo RB-13
  document.querySelectorAll("[data-return-form]").forEach(function (form) {
    var DMG_LIGHT = "Hư hỏng nhẹ";
    var DMG_MEDIUM = "Hư hỏng trung bình";
    var DMG_SEVERE = "Mất hoặc hư hỏng không thể sử dụng";

    var stateRadios = form.querySelectorAll('input[name="return_state"]');
    var damageRadios = form.querySelectorAll('input[name="damage_type"]');
    var damagePanel = form.querySelector("[data-damage-panel]");
    var pointsGroup = form.querySelector("[data-points-group]");
    var pointsInput = form.querySelector('input[name="damage_points"]');
    var pointsHint = form.querySelector("[data-points-hint]");
    var pointsClampNote = form.querySelector("[data-points-clamp-note]");
    var fixedPointsNote = form.querySelector("[data-fixed-points-note]");
    var compGroup = form.querySelector("[data-comp-group]");
    var compSelect = form.querySelector('select[name="compensation_method"]');
    var repairGroup = form.querySelector("[data-repair-group]");
    if (!damagePanel) return;

    function setSectionVisible(el, visible) {
      if (!el) return;
      el.hidden = !visible;
      el.classList.toggle("d-none", !visible);
      el.querySelectorAll("input, select, textarea").forEach(function (ctrl) {
        ctrl.disabled = !visible;
      });
    }

    function selectedValue(nodes) {
      for (var i = 0; i < nodes.length; i++) {
        if (nodes[i].checked) return nodes[i].value;
      }
      return "";
    }

    function currentBounds(dmg) {
      if (dmg === DMG_LIGHT) return { min: 1, max: 10 };
      if (dmg === DMG_MEDIUM) return { min: 10, max: 30 };
      return null;
    }

    function clampPoints(onBlur) {
      if (!pointsInput || pointsInput.disabled) return;
      var dmg = selectedValue(damageRadios);
      var bounds = currentBounds(dmg);
      if (!bounds) return;

      var digits = (pointsInput.value || "").replace(/\D+/g, "");
      if (digits !== pointsInput.value) {
        pointsInput.value = digits;
      }
      if (!digits) {
        if (pointsClampNote) pointsClampNote.textContent = "";
        return;
      }

      var num = parseInt(digits, 10);
      if (num > bounds.max) {
        pointsInput.value = String(bounds.max);
        if (pointsClampNote) {
          pointsClampNote.textContent = "Đã tự giới hạn tối đa " + bounds.max + " điểm với " + dmg + ".";
        }
      } else if (onBlur && num < bounds.min) {
        pointsInput.value = String(bounds.min);
        if (pointsClampNote) {
          pointsClampNote.textContent = "Đã tự điều chỉnh tối thiểu " + bounds.min + " điểm với " + dmg + ".";
        }
      } else if (pointsClampNote) {
        pointsClampNote.textContent = "";
      }
    }

    function sync(shouldClamp) {
      var isDamaged = selectedValue(stateRadios) === "damaged";
      setSectionVisible(damagePanel, isDamaged);

      damageRadios.forEach(function (r, idx) {
        r.required = isDamaged && idx === 0;
      });

      if (!isDamaged) {
        if (pointsClampNote) pointsClampNote.textContent = "";
        return;
      }

      var dmg = selectedValue(damageRadios);
      var bounds = currentBounds(dmg);
      var showPoints = bounds !== null;
      var isSevere = dmg === DMG_SEVERE;

      setSectionVisible(pointsGroup, showPoints);
      setSectionVisible(repairGroup, showPoints);
      setSectionVisible(fixedPointsNote, isSevere);
      setSectionVisible(compGroup, isSevere);

      if (pointsInput) {
        pointsInput.required = showPoints;
        if (bounds) {
          pointsInput.min = String(bounds.min);
          pointsInput.max = String(bounds.max);
          if (pointsHint) {
            pointsHint.textContent = "Nhập từ " + bounds.min + " đến " + bounds.max + " điểm.";
          }
          if (shouldClamp) clampPoints(false);
        } else if (pointsClampNote) {
          pointsClampNote.textContent = "";
        }
      }

      if (compSelect) {
        compSelect.required = isSevere;
      }
    }

    if (form.getAttribute("data-server-damaged") === "1") {
      var dmgStateRadio = form.querySelector('input[name="return_state"][value="damaged"]');
      if (dmgStateRadio) dmgStateRadio.checked = true;
    }

    stateRadios.forEach(function (r) {
      r.addEventListener("change", function () { sync(true); });
    });
    damageRadios.forEach(function (r) {
      r.addEventListener("change", function () { sync(true); });
    });

    if (pointsInput) {
      pointsInput.addEventListener("keydown", function (e) {
        if (e.key === "e" || e.key === "E" || e.key === "+" || e.key === "-" || e.key === "." || e.key === ",") {
          e.preventDefault();
        }
      });
      pointsInput.addEventListener("input", function () {
        clampPoints(false);
      });
      pointsInput.addEventListener("blur", function () {
        clampPoints(true);
      });
    }

    sync(false);
  });
});
