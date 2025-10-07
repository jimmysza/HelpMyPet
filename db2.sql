-- Crear base de datos y usarla
CREATE DATABASE IF NOT EXISTS helpmypet;
USE helpmypet;

-- =========================================
-- 1️⃣ Tabla de usuarios
-- =========================================
CREATE TABLE usuarios (
    id INT AUTO_INCREMENT PRIMARY KEY,
    nombre_usuario VARCHAR(50) NOT NULL UNIQUE,
    contrasena VARCHAR(255) NOT NULL,
    correo VARCHAR(255) NOT NULL UNIQUE,
    nombre VARCHAR(100) NOT NULL,
    telefono VARCHAR(20) NOT NULL,
    nivel_usuario ENUM('administrador', 'usuario') NOT NULL,
    reset_token VARCHAR(100) NULL,
    reset_token_expiration DATETIME NULL
);

-- =========================================
-- 2️⃣ Tabla de mascotas
-- =========================================
CREATE TABLE mascotas (
    id INT AUTO_INCREMENT PRIMARY KEY,
    nombre VARCHAR(100) NOT NULL,
    foto VARCHAR(255),
    qr_code VARCHAR(255) UNIQUE,
    dueño_id INT NOT NULL,
    estado ENUM('perdido', 'activo') NOT NULL DEFAULT 'activo',
    FOREIGN KEY (dueño_id) REFERENCES usuarios(id)
);

-- =========================================
-- 3️⃣ Tabla de productos
-- =========================================
CREATE TABLE productos (
    id INT AUTO_INCREMENT PRIMARY KEY,
    nombre VARCHAR(255) NOT NULL,
    descripcion TEXT,
    precio DECIMAL(10, 2) NOT NULL,
    imagen VARCHAR(255)
);

-- =========================================
-- 4️⃣ Tabla de pedidos
-- =========================================
CREATE TABLE pedidos (
    id INT AUTO_INCREMENT PRIMARY KEY,
    usuario_id INT,
    nombre_cliente VARCHAR(255) NOT NULL,
    email_cliente VARCHAR(255) NOT NULL,
    total DECIMAL(10, 2) NOT NULL,
    fecha TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    imagen VARCHAR(255),
    FOREIGN KEY (usuario_id) REFERENCES usuarios(id)
);

-- =========================================
-- 5️⃣ Detalles de pedido
-- =========================================
CREATE TABLE detalles_pedido (
    id INT AUTO_INCREMENT PRIMARY KEY,
    pedido_id INT NOT NULL,
    producto_id INT NOT NULL,
    cantidad INT NOT NULL,
    precio DECIMAL(10, 2) NOT NULL,
    FOREIGN KEY (pedido_id) REFERENCES pedidos(id),
    FOREIGN KEY (producto_id) REFERENCES productos(id)
);

-- =========================================
-- 6️⃣ Datos iniciales para productos
-- =========================================
INSERT INTO productos (nombre, descripcion, precio, imagen) VALUES
('Collar Básico', 'Rastreo GPS en tiempo real, alertas de zona segura, batería de larga duración.', 49.99, 'collar1.webp'),
('Collar Premium', 'Todo lo del básico, más monitoreo de actividad y resistencia al agua IP67.', 79.99, 'collar2.webp'),
('Collar Mini', 'Diseño ligero y compacto para mascotas pequeñas, con las mismas funciones premium.', 69.99, 'collar3.webp');

-- =========================================
-- 7️⃣ Datos iniciales para usuarios
-- =========================================
INSERT INTO usuarios (nombre_usuario, contrasena, correo, nombre, telefono, nivel_usuario) VALUES
('admin', 'pbkdf2:sha256:600000$fA1hQjO2$36a3c98b63e18a0e38a6a68d0d5b0c793f18e1d51a6d953d61a332a67e58a25c', 'admin@example.com', 'Administrador Principal', '555-123-4567', 'administrador'),

('usuario', 'pbkdf2:sha256:600000$xZ8sR2p5$6c6a46b38c35d90e625a81e9f1a23e5a4d65c4f27f8a85f83c1d93a5e15c32b5', 'usuario@example.com', 'Usuario Normal', '555-987-6543', 'usuario');

-- =========================================
-- 8️⃣ Tabla de PQR (Petición, Queja, Reclamo)
-- Archivo agregado por: Víctor Nieto
-- =========================================
CREATE TABLE pqr (
    id INT AUTO_INCREMENT PRIMARY KEY,
    usuario_id INT NOT NULL,
    asunto VARCHAR(255) NOT NULL,
    descripcion TEXT NOT NULL,
    fecha_creacion TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    estado ENUM('abierto', 'en_proceso', 'resuelto') NOT NULL DEFAULT 'abierto',
    respuesta_admin TEXT,
    fecha_respuesta TIMESTAMP NULL,
    FOREIGN KEY (usuario_id) REFERENCES usuarios(id) ON DELETE CASCADE
);
