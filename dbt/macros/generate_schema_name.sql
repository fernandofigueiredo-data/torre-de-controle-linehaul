{# Usa o schema configurado (staging, mart) sem prefixo, como numa base de produção. #}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {{ custom_schema_name if custom_schema_name is not none else target.schema }}
{%- endmacro %}
