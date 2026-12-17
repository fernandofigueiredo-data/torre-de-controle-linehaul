{% macro minutos(fim, inicio) -%}
    (extract(epoch from ({{ fim }} - {{ inicio }})) / 60.0)
{%- endmacro %}
