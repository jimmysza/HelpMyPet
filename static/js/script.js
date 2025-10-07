document.addEventListener('DOMContentLoaded', function() {
    const loginForm = document.querySelector('.login-container form');
    if (loginForm) {
        loginForm.addEventListener('submit', function(event) {
            const nombreUsuario = document.getElementById('nombre_usuario').value;
            const contrasena = document.getElementById('contrasena').value;

            if (nombreUsuario.trim() === '' || contrasena.trim() === '') {
                alert('Por favor, completa todos los campos.');
                event.preventDefault(); // Evita que el formulario se envíe
            }
        });
    }
});

const openNav = document.getElementById("open-nav")
const closeNav = document.getElementById("close-nav")
const nav = document.querySelector(".nav-ul")
const navPhone = document.querySelector(".nav-phone")



openNav.addEventListener("click", (e) => {
    e.preventDefault();
    nav.classList.add("show");
    navPhone.classList.add("hidden");
    document.body.classList.add("lock-screen"); // ✅ Correcto 
});


closeNav.addEventListener("click", (e) => {
    e.preventDefault();
    nav.classList.remove("show");
    navPhone.classList.remove("hidden");
});



window.addEventListener("scroll", () => {
    if (window.scrollY > 0) {
        nav.classList.add("nav-blur");
    } else {
        nav.classList.remove("nav-blur");
    }
});
window.addEventListener("scroll", () => {
    if (window.innerWidth > 653) {
        if (window.scrollY > 0) {
            navUl.classList.add("nav-blur");
        } else {
            navUl.classList.remove("nav-blur");
        }
    }
});