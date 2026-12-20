proxy_pass $fixsnap_upstream;
proxy_http_version 1.1;
proxy_set_header Connection "";
proxy_set_header Host $server_name;
# Не доверяем заголовкам, которые прислал клиент.
proxy_set_header X-Real-IP $remote_addr;
proxy_set_header X-Forwarded-For $remote_addr;
proxy_set_header X-Forwarded-Proto https;
proxy_set_header X-Forwarded-Host "";
proxy_set_header Forwarded "";
proxy_set_header X-Request-ID $request_id;
proxy_hide_header Cache-Control;
proxy_hide_header X-Request-ID;
proxy_request_buffering on;
proxy_buffering off;
proxy_intercept_errors off;
proxy_connect_timeout 5s;
proxy_send_timeout 65s;
proxy_read_timeout 75s;
