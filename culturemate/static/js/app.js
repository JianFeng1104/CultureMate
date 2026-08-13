const revealItems = document.querySelectorAll(
  ".culture-hero > *, .manifesto, .principles article, .person-card, .partner-card, .invitation-card, .form-card, .form-section"
);

if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
  revealItems.forEach((item) => item.classList.add("is-visible"));
} else {
  const observer = new IntersectionObserver(
    (entries) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          entry.target.classList.add("is-visible");
          observer.unobserve(entry.target);
        }
      });
    },
    { threshold: 0.08 }
  );
  revealItems.forEach((item) => observer.observe(item));
}
