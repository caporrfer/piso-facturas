# Piso Facturas

Web minimalista para controlar pagos del piso por mes:
- alquiler, luz, agua y gas
- estado pagado/pendiente por mes
- subida de PDF para marcar factura como pagada
- persistencia con SQLite en `./data`
- lista de últimos PDFs subidos
- importes base editables

## Levantar con Docker Compose

```bash
cd ~/docker/piso-facturas
sudo docker compose up -d --build
```

Después abre:

```text
http://IP_DE_TU_RPI:8090
```
