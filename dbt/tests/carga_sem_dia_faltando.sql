-- A rotina diária não pode pular dia.
select data_operacao
from (select data_operacao, lag(data_operacao) over (order by data_operacao) as anterior
        from {{ source('raw', 'controle_carga') }}) d
where anterior is not null and data_operacao - anterior <> 1
