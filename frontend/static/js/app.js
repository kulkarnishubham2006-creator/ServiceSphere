/* ==========================================================================
   ServiceSphere — Next-Generation Interactive JavaScript Layer 2026
   ========================================================================== */

document.addEventListener("DOMContentLoaded", function () {
  // 1. Mobile Menu Toggle with Smooth Animation
  const mobileToggle = document.getElementById("mobileToggle");
  const navMenu = document.getElementById("navMenu");

  if (mobileToggle && navMenu) {
    mobileToggle.addEventListener("click", function () {
      navMenu.classList.toggle("active");
      const icon = mobileToggle.querySelector("i");
      if (icon) {
        icon.classList.toggle("fa-bars");
        icon.classList.toggle("fa-xmark");
      }
    });

    // Close menu when clicking outside
    document.addEventListener("click", function (e) {
      if (!navMenu.contains(e.target) && !mobileToggle.contains(e.target) && navMenu.classList.contains("active")) {
        navMenu.classList.remove("active");
        const icon = mobileToggle.querySelector("i");
        if (icon) {
          icon.classList.add("fa-bars");
          icon.classList.remove("fa-xmark");
        }
      }
    });
  }

  // 2. Navbar Elevation on Scroll
  const navbar = document.querySelector(".navbar");
  if (navbar) {
    window.addEventListener("scroll", () => {
      if (window.scrollY > 15) {
        navbar.style.boxShadow = "0 8px 30px rgba(15, 23, 42, 0.08)";
        navbar.style.background = "rgba(255, 255, 255, 0.94)";
      } else {
        navbar.style.boxShadow = "0 4px 20px -2px rgba(15, 23, 42, 0.03)";
        navbar.style.background = "rgba(255, 255, 255, 0.88)";
      }
    });
  }

  // 3. Auto-Dismiss Flash Messages with Smooth Animation
  const flashMessages = document.querySelectorAll(".flash-message");
  flashMessages.forEach((flash) => {
    const closeBtn = flash.querySelector(".flash-close");
    if (closeBtn) {
      closeBtn.addEventListener("click", () => {
        flash.style.opacity = "0";
        flash.style.transform = "translateY(-10px)";
        flash.style.transition = "all 0.3s ease";
        setTimeout(() => flash.remove(), 300);
      });
    }
    setTimeout(() => {
      flash.style.opacity = "0";
      flash.style.transform = "translateY(-10px)";
      flash.style.transition = "all 0.4s ease";
      setTimeout(() => flash.remove(), 400);
    }, 5000);
  });

  // 4. Provider Availability Toggle (AJAX)
  const availToggle = document.getElementById("availabilityToggle");
  if (availToggle) {
    availToggle.addEventListener("change", function () {
      const statusText = document.getElementById("availabilityText");
      fetch("/provider/toggle-availability", {
        method: "POST",
        headers: {
          "Content-Type": "application/json"
        }
      })
        .then((res) => res.json())
        .then((data) => {
          if (data.success) {
            if (statusText) {
              statusText.textContent = data.availability;
              statusText.style.color = data.availability === "Available" ? "var(--success-dark)" : "var(--danger-dark)";
            }
          } else {
            alert(data.error || "Failed to update availability status");
            availToggle.checked = !availToggle.checked;
          }
        })
        .catch((err) => {
          console.error("Availability toggle error:", err);
          availToggle.checked = !availToggle.checked;
        });
    });
  }

  // 5. Booking Modal Handlers
  window.openBookingModal = function () {
    const modal = document.getElementById("bookingModal");
    if (modal) {
      modal.classList.add("active");
      document.body.style.overflow = "hidden";
      document.dispatchEvent(new CustomEvent("booking-modal-opened"));
    }
  };

  window.closeBookingModal = function () {
    const modal = document.getElementById("bookingModal");
    if (modal) {
      modal.classList.remove("active");
      document.body.style.overflow = "";
    }
  };

  // 6. Review Modal Handlers
  window.openReviewModal = function () {
    const modal = document.getElementById("reviewModal");
    if (modal) {
      modal.classList.add("active");
      document.body.style.overflow = "hidden";
    }
  };

  window.closeReviewModal = function () {
    const modal = document.getElementById("reviewModal");
    if (modal) {
      modal.classList.remove("active");
      document.body.style.overflow = "";
    }
  };

  // 7. Modal Click-Outside & ESC Key Close
  document.querySelectorAll(".modal-overlay").forEach((modal) => {
    modal.addEventListener("click", function (e) {
      if (e.target === this) {
        this.classList.remove("active");
        document.body.style.overflow = "";
      }
    });
  });

  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape") {
      document.querySelectorAll(".modal-overlay.active").forEach((m) => {
        m.classList.remove("active");
        document.body.style.overflow = "";
      });
    }
  });

  // 8. Notification Badge Mark Read
  const notifBtn = document.getElementById("notificationBell");
  if (notifBtn) {
    notifBtn.addEventListener("click", function () {
      const badge = this.querySelector(".badge-count");
      if (badge) {
        fetch("/notifications/mark-read", { method: "POST" })
          .then((r) => r.json())
          .then((data) => {
            if (data.success) {
              badge.remove();
            }
          })
          .catch(() => {});
      }
    });
  }
});
