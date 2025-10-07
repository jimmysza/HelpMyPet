const navbarMenu = document.getElementById("menu");
const burgerMenu = document.getElementById("burger");
const headerMenu = document.getElementById("header");
const overlayMenu = document.querySelector(".overlay");

// Open Close Navbar Menu on Click Burger
if (burgerMenu && navbarMenu) {
    burgerMenu.addEventListener("click", () => {
        burgerMenu.classList.toggle("is-active");
        navbarMenu.classList.toggle("is-active");
    });
}

// Close Navbar Menu on Click Links
document.querySelectorAll(".menu-link").forEach((link) => {
    link.addEventListener("click", () => {
        burgerMenu.classList.remove("is-active");
        navbarMenu.classList.remove("is-active");
    });
});

// Fixed Navbar Menu on Window Resize
window.addEventListener("resize", () => {
    if (window.innerWidth >= 768) {
        if (navbarMenu.classList.contains("is-active")) {
            navbarMenu.classList.remove("is-active");
            overlayMenu.classList.remove("is-active");
        }
    }
});

document.addEventListener('DOMContentLoaded', () => {
    const container = document.querySelector('.carousel-container');
    const list = container.querySelector('.mascotas-perdidas');
    const cards = list.querySelectorAll('.card-perdidas');
    const prev = container.querySelector('.prev');
    const next = container.querySelector('.next');

    if (cards.length > 3) {
        container.classList.add('carousel-active');

        const scrollStep = cards[0].offsetWidth + 24;

        prev.addEventListener('click', () => {
            list.scrollBy({ left: -scrollStep, behavior: 'smooth' });
        });

        next.addEventListener('click', () => {
            list.scrollBy({ left: scrollStep, behavior: 'smooth' });
        });
    } else {
        
        prev.style.display = 'none';
        next.style.display = 'none';
    }
});

