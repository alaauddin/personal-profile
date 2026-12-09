document.addEventListener('DOMContentLoaded', () => {
    const root = document.documentElement;

    // --- Theme toggle (light / dark, remembered) ---
    const themeBtn = document.getElementById('theme-toggle');
    if (themeBtn) {
        themeBtn.addEventListener('click', () => {
            const next = root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
            root.setAttribute('data-theme', next);
            localStorage.setItem('theme', next);
        });
    }

    // --- Sticky nav background on scroll ---
    const nav = document.getElementById('nav');
    const onScroll = () => nav && nav.classList.toggle('scrolled', window.scrollY > 20);
    onScroll();
    window.addEventListener('scroll', onScroll, { passive: true });

    // --- Mobile menu ---
    const menuBtn = document.getElementById('menu-btn');
    const navLinks = document.getElementById('nav-links');
    if (menuBtn && navLinks) {
        const setOpen = (open) => {
            navLinks.classList.toggle('open', open);
            menuBtn.setAttribute('aria-expanded', String(open));
        };
        menuBtn.addEventListener('click', () => setOpen(!navLinks.classList.contains('open')));
        navLinks.querySelectorAll('a').forEach((a) => a.addEventListener('click', () => setOpen(false)));
        document.addEventListener('keydown', (e) => e.key === 'Escape' && setOpen(false));
    }

    // --- Reveal on scroll (with a light stagger for siblings) ---
    const revealEls = document.querySelectorAll('.reveal');
    if ('IntersectionObserver' in window) {
        const io = new IntersectionObserver((entries) => {
            entries.forEach((entry) => {
                if (!entry.isIntersecting) return;
                const el = entry.target;
                const siblings = Array.from(el.parentElement.children).filter((c) => c.classList.contains('reveal'));
                const idx = Math.max(0, siblings.indexOf(el));
                el.style.transitionDelay = `${Math.min(idx, 6) * 60}ms`;
                el.classList.add('in');
                io.unobserve(el);
            });
        }, { threshold: 0.12, rootMargin: '0px 0px -40px 0px' });
        revealEls.forEach((el) => io.observe(el));
    } else {
        revealEls.forEach((el) => el.classList.add('in'));
    }

    // --- Logo fallback: show the initial if an uploaded logo is missing ---
    document.querySelectorAll('.xp-logo img, .edu-logo img, .cert-icon img').forEach((img) => {
        const fallback = () => {
            const box = img.parentElement;
            box.textContent = (img.alt || '?').trim().charAt(0).toUpperCase();
            box.classList.add('logo-initial');
        };
        if (img.complete && img.naturalWidth === 0) fallback();
        else img.addEventListener('error', fallback);
    });

    // --- Project image fallback: show a placeholder if a screenshot is missing ---
    document.querySelectorAll('.project-media img, .case-media img').forEach((img) => {
        const fallback = () => {
            const box = img.parentElement;
            const initials = (img.alt || '').replace(/ screenshot$/, '').slice(0, 2);
            box.innerHTML = '<div class="project-fallback"><span></span></div>';
            box.querySelector('span').textContent = initials;
        };
        if (img.complete && img.naturalWidth === 0 && img.getAttribute('src')) fallback();
        else img.addEventListener('error', fallback);
    });

    // --- Highlight active nav link ---
    const links = document.querySelectorAll('.nav-links a[href^="#"]');
    const sections = Array.from(links)
        .map((l) => document.querySelector(l.getAttribute('href')))
        .filter(Boolean);
    if (sections.length && 'IntersectionObserver' in window) {
        const spy = new IntersectionObserver((entries) => {
            entries.forEach((entry) => {
                if (!entry.isIntersecting) return;
                links.forEach((l) => l.classList.toggle('active', l.getAttribute('href') === `#${entry.target.id}`));
            });
        }, { rootMargin: '-45% 0px -50% 0px' });
        sections.forEach((s) => spy.observe(s));
    }
});
