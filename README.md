# CS50 Finance - Sistema de Gestión de Acciones

Este proyecto es una aplicación web para gestionar la compra y venta de acciones en tiempo real, desarrollada originalmente para el curso **CS50's Introduction to Computer Science** de Harvard.

## Mejoras Implementadas
A diferencia de la versión base, he rediseñado la arquitectura para utilizar una **Base de Datos Normalizada**:
- **Tabla `stocks`**: Centraliza los símbolos y nombres de las empresas para evitar redundancia.
- **Tabla `portfolio`**: Mantiene un resumen del estado actual de los activos del usuario.
- **Historial Unificado**: Implementación de consultas SQL complejas (`UNION ALL`) para mostrar compras y ventas cronológicamente.

## Créditos
- Infraestructura base y herramientas: **CS50 Library**.
- Lógica de negocio y diseño de base de datos relacional: Mi autoría.
