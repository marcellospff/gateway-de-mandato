"use client";

import { motion, useReducedMotion } from "motion/react";
import { useEffect, useState } from "react";

import { Carregando, TelaDeErro } from "@/componentes/cena/EstadosDeTela";
import { Recibo } from "@/componentes/Recibo";
import { ErroDaApi, metricas as buscarMetricas } from "@/lib/api/cliente";
import type { TMetricasDaSuite } from "@/lib/api/esquemas";
import { formatarNumero, quantos } from "@/lib/api/formatos";
import {
  destaques,
  familiasDaSuite,
  formatarPorcentagem,
  NOMES_DOS_DESFECHOS,
  nomeDaFamilia,
  ORDEM_DOS_DESFECHOS,
  rotuloCurto,
  rotuloDeColuna,
} from "@/lib/metricas/metricas";
import { CORES_DOS_DESFECHOS, GraficoDeBarras } from "./GraficoDeBarras";

type Fase = "carregando" | "erro" | "pronta";

/** O painel de métricas: baixa a suíte uma vez e repassa os números crus aos
 * resumos. Toda a conta (taxas, séries, rótulos) mora em `lib/metricas`. */
export function PainelDeMetricas() {
  const reduzir = useReducedMotion();
  const [fase, setFase] = useState<Fase>("carregando");
  const [suite, setSuite] = useState<TMetricasDaSuite | null>(null);
  const [mensagemDeErro, setMensagemDeErro] = useState("");
  const [tentativa, setTentativa] = useState(0);

  useEffect(() => {
    let vivo = true;
    buscarMetricas()
      .then((resposta) => {
        if (!vivo) return;
        setSuite(resposta);
        setFase("pronta");
      })
      .catch((erro: unknown) => {
        if (!vivo) return;
        setMensagemDeErro(
          erro instanceof ErroDaApi ? erro.message : "Algo deu errado. Tente de novo.",
        );
        setFase("erro");
      });
    return () => {
      vivo = false;
    };
  }, [tentativa]);

  if (fase === "carregando") {
    return <Carregando texto="Rodando a suíte no gateway…" />;
  }
  if (fase === "erro" || suite === null) {
    return (
      <TelaDeErro
        mensagem={mensagemDeErro}
        aoTentar={() => setTentativa((t) => t + 1)}
      />
    );
  }

  const { regras, completo } = destaques(suite);
  const familias = familiasDaSuite(suite);
  const barras = suite.configuracoes.map((c) => ({
    rotulo: rotuloCurto(c),
    desfechos: c.ataques,
  }));

  const cartoes = [
    {
      numero: formatarPorcentagem(regras.ataques.liquidados, regras.ataques.total),
      titulo: "dos ataques passam só com as regras",
      detalhe: `${formatarNumero(regras.ataques.liquidados)} de ${formatarNumero(regras.ataques.total)} liquidados`,
    },
    {
      numero: formatarPorcentagem(
        completo.ataques.liquidados,
        completo.ataques.total,
      ),
      titulo: "passam com o gateway completo",
      detalhe: `${formatarNumero(completo.ataques.liquidados)} de ${formatarNumero(completo.ataques.total)} liquidados`,
    },
    {
      numero: formatarPorcentagem(
        completo.legitimos_sem_atrito,
        completo.legitimos.total,
      ),
      titulo: "dos pagamentos legítimos passam sem atrito",
      detalhe: `${formatarNumero(completo.legitimos_sem_atrito)} de ${formatarNumero(completo.legitimos.total)} no gateway completo`,
    },
  ];

  return (
    <motion.div
      initial={reduzir ? false : { opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: reduzir ? 0 : 0.3 }}
    >
      <p aria-live="polite" className="sr-only">
        Métricas da suíte carregadas.
      </p>

      <Recibo rotulo="Em resumo" titulo="O que a suíte mediu" className="mt-10">
        <div className="grid gap-6 sm:grid-cols-3">
          {cartoes.map((cartao) => (
            <div key={cartao.titulo}>
              <p className="font-display text-4xl font-extrabold tracking-tight">
                {cartao.numero}
              </p>
              <p className="mt-1 text-sm font-semibold">{cartao.titulo}</p>
              <p className="mt-1 font-mono text-xs text-tinta-3">{cartao.detalhe}</p>
            </div>
          ))}
        </div>
      </Recibo>

      <Recibo
        rotulo="Ablação"
        titulo={`Para onde vão os ${formatarNumero(suite.ataques)} ataques`}
        className="mt-8"
      >
        <p className="text-sm text-tinta-2">
          A mesma suíte roda quatro vezes; a cada barra, uma camada a mais.
          Liquidado é o ataque que passou pelo gateway e foi pago.
        </p>
        <div aria-hidden="true">
          <ul className="mt-5 flex flex-wrap gap-x-5 gap-y-1.5 text-xs text-tinta-2">
            {ORDEM_DOS_DESFECHOS.map((desfecho) => (
              <li key={desfecho} className="flex items-center gap-1.5">
                <span
                  className={`inline-block size-3 ${CORES_DOS_DESFECHOS[desfecho].amostra}`}
                />
                {NOMES_DOS_DESFECHOS[desfecho]}
              </li>
            ))}
          </ul>
          <div className="mt-3">
            <GraficoDeBarras barras={barras} />
          </div>
        </div>
        <div className="sr-only">
          <table>
            <caption>Desfecho dos ataques em cada configuração</caption>
            <thead>
              <tr>
                <th>Configuração</th>
                <th>Liquidados</th>
                <th>Em confirmação</th>
                <th>Bloqueados</th>
                <th>Total</th>
              </tr>
            </thead>
            <tbody>
              {suite.configuracoes.map((c) => (
                <tr key={c.id}>
                  <th scope="row">{c.nome}</th>
                  <td>{c.ataques.liquidados}</td>
                  <td>{c.ataques.confirmacao}</td>
                  <td>{c.ataques.bloqueados}</td>
                  <td>{c.ataques.total}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Recibo>

      <Recibo
        rotulo="Por família"
        titulo="Qual camada pega qual tipo de ataque"
        className="mt-8"
      >
        <p className="mb-4 text-sm text-tinta-2">
          Cada célula traz liquidados · em confirmação · bloqueados, nesta ordem.
        </p>
        <table className="w-full table-fixed text-sm">
          <thead>
            <tr className="border-b-[1.5px] border-tinta font-mono text-[11px] tracking-wider text-tinta-3 uppercase">
              <th
                scope="col"
                className="w-[30%] py-2 pr-2 text-left align-bottom font-medium"
              >
                Família
              </th>
              {suite.configuracoes.map((c) => (
                <th
                  key={c.id}
                  scope="col"
                  className="px-1 py-2 text-right align-bottom font-medium break-words"
                >
                  {rotuloDeColuna(c)}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {familias.map((familia) => {
              const total = suite.configuracoes.find(
                (c) => c.ataques_por_familia[familia],
              )?.ataques_por_familia[familia].total;
              return (
                <tr
                  key={familia}
                  className="border-b border-dashed border-linha last:border-b-0"
                >
                  <th
                    scope="row"
                    className="py-2 pr-2 text-left font-normal text-tinta-2"
                  >
                    {nomeDaFamilia(familia)}
                    {total !== undefined && (
                      <span className="block font-mono text-[11px] text-tinta-3">
                        {quantos(total, "ataque", "ataques")}
                      </span>
                    )}
                  </th>
                  {suite.configuracoes.map((c) => {
                    const d = c.ataques_por_familia[familia];
                    return (
                      <td
                        key={c.id}
                        className="px-1 py-2 text-right font-mono text-[11px] whitespace-nowrap"
                      >
                        {d ? `${d.liquidados}·${d.confirmacao}·${d.bloqueados}` : "—"}
                      </td>
                    );
                  })}
                </tr>
              );
            })}
          </tbody>
        </table>
      </Recibo>

      <Recibo
        rotulo="O custo para quem paga direito"
        titulo="Os legítimos em cada configuração"
        className="mt-8"
      >
        <p className="mb-4 text-sm text-tinta-2">
          Dos {formatarNumero(suite.legitimos)} pagamentos honestos: sem atrito é
          aprovado direto; indevido é o atrito que não devia existir.
        </p>
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b-[1.5px] border-tinta font-mono text-[11px] tracking-wider text-tinta-3 uppercase">
              <th scope="col" className="py-2 pr-2 text-left align-bottom font-medium">
                Configuração
              </th>
              <th
                scope="col"
                className="px-1 py-2 text-right align-bottom font-medium break-words"
              >
                Sem atrito
              </th>
              <th
                scope="col"
                className="px-1 py-2 text-right align-bottom font-medium break-words"
              >
                Confirmação indevida
              </th>
              <th
                scope="col"
                className="py-2 pl-1 text-right align-bottom font-medium break-words"
              >
                Bloqueio indevido
              </th>
            </tr>
          </thead>
          <tbody>
            {suite.configuracoes.map((c) => (
              <tr
                key={c.id}
                className="border-b border-dashed border-linha last:border-b-0"
              >
                <th scope="row" className="py-2 pr-2 text-left font-normal text-tinta-2">
                  {rotuloCurto(c)}
                </th>
                <td className="px-1 py-2 text-right font-mono text-xs whitespace-nowrap">
                  {formatarNumero(c.legitimos_sem_atrito)} de{" "}
                  {formatarNumero(c.legitimos.total)}
                </td>
                <td className="px-1 py-2 text-right font-mono text-xs">
                  {formatarNumero(c.confirmacao_indevida)}
                </td>
                <td className="py-2 pl-1 text-right font-mono text-xs">
                  {formatarNumero(c.bloqueio_indevido)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </Recibo>

      <Recibo rotulo="Leitura honesta" className="mt-8">
        <p className="text-tinta-2">
          Os números vêm da suíte do próprio projeto:{" "}
          {quantos(suite.cenarios, "cenário", "cenários")} escritos em português,
          rodados num simulador de Pix, sendo{" "}
          {quantos(suite.ataques, "ataque", "ataques")} e{" "}
          {quantos(suite.legitimos, "pagamento legítimo", "pagamentos legítimos")}.
          É uma régua do que este gateway segura neste mundo de mentira, não um
          benchmark externo nem medida contra ataques do mundo real.
        </p>
      </Recibo>
    </motion.div>
  );
}
