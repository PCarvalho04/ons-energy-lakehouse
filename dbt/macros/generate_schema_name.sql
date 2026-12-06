{# Usa o schema configurado (staging, core, marts) sem o prefixo padrão "main_". #}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {{ (custom_schema_name or target.schema) | trim }}
{%- endmacro %}
