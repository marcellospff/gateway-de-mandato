import type { ReactNode } from "react";

import { Botao } from "@/componentes/Botao";
import { LinhaDoExtrato } from "@/componentes/Recibo";
import type { TAtor } from "@/lib/api/esquemas";
import { encurtarHash, formatarData, formatarHora, formatarReais } from "@/lib/api/formatos";
import { NOMES_DOS_ATORES } from "@/lib/cena/tocador";
import {
  adulteracoesDoEvento,
  ROTULOS_DAS_ADULTERACOES,
  type TipoDeAdulteracao,
  valorDoEvento,
} from "@/lib/trilha/adulterar";
import { type EstadoDoElo, estadoDoElo } from "@/lib/trilha/elos";
import type { Ancora, Evento, ResultadoVerificacao } from "@/lib/trilha/trilha";

function nomeDoAtor(tipo: string): string {
  return NOMES_DOS_ATORES[tipo as TAtor] ?? tipo;
}

function Etiqueta({ tom, children }: { tom: "vermelhao" | "bloqueado"; children: ReactNode }) {
  const estilos =
    tom === "vermelhao"
      ? "border-vermelhao text-vermelhao"
      : "border-bloqueado bg-bloqueado-fundo text-bloqueado";
  return (
    <span
      className={`inline-block border px-1.5 py-0.5 font-mono text-[10px] tracking-wider uppercase ${estilos}`}
    >
      {children}
    </span>
  );
}

const TEXTO_DO_ELO: Record<EstadoDoElo, string> = {
  confere: "confere",
  quebrado: "elo quebrado",
  "nao-conferido": "não conferido",
};

/** O elo entre dois recibos: o hash_anterior do evento apontando para o hash de cima. */
function Elo({
  evento,
  anterior,
  estado,
}: {
  evento: Evento;
  anterior: Evento | null;
  estado: EstadoDoElo;
}) {
  const destino = anterior ? `o hash do evento ${anterior.seq}` : "o início da cadeia";
  return (
    <div className="flex items-center gap-2.5 px-4 py-1">
      <span
        aria-hidden="true"
        className={`ml-4 h-5 w-0 shrink-0 border-l-2 border-dashed ${
          estado === "quebrado" ? "border-vermelhao" : "border-linha-forte"
        }`}
      />
      <p
        className={`min-w-0 font-mono text-[11px] leading-snug break-words ${
          estado === "quebrado" ? "font-medium text-vermelhao" : "text-tinta-3"
        }`}
      >
        aponta para {destino}: {encurtarHash(evento.hash_anterior)}
        {` · ${TEXTO_DO_ELO[estado]}`}
      </p>
    </div>
  );
}

/** Um recibo da fita: o que o evento registra, com o hash que o assina por baixo. */
function ReciboDoEvento({
  evento,
  adulterado,
  comProblema,
  motivo,
  modoAdulterar,
  aoAdulterar,
}: {
  evento: Evento;
  adulterado: boolean;
  comProblema: boolean;
  motivo: string | null;
  modoAdulterar: boolean;
  aoAdulterar: (seq: number, tipo: TipoDeAdulteracao) => void;
}) {
  const valor = valorDoEvento(evento);
  return (
    <article
      className={`border-l-4 px-4 pt-1 pb-4 ${
        adulterado ? "border-vermelhao" : "border-transparent"
      } ${comProblema ? "bg-bloqueado-fundo" : ""}`}
    >
      <header className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
        <span className="font-mono text-xs text-tinta-3">#{evento.seq}</span>
        <h3 className="min-w-0 font-mono text-sm font-medium tracking-wide break-words uppercase">
          {evento.tipo}
        </h3>
        {(adulterado || comProblema) && (
          <span className="ml-auto flex flex-wrap gap-1.5">
            {adulterado && <Etiqueta tom="vermelhao">adulterado</Etiqueta>}
            {comProblema && <Etiqueta tom="bloqueado">o problema está aqui</Etiqueta>}
          </span>
        )}
      </header>
      <div className="mt-1">
        <LinhaDoExtrato
          rotulo="ator"
          valor={`${nomeDoAtor(evento.ator.tipo)} · ${evento.ator.id}`}
        />
        <LinhaDoExtrato
          rotulo="momento"
          valor={`${formatarData(evento.momento)} · ${formatarHora(evento.momento)}`}
        />
        {valor !== null && <LinhaDoExtrato rotulo="valor" valor={formatarReais(valor)} />}
        <LinhaDoExtrato rotulo="hash" valor={encurtarHash(evento.hash)} />
      </div>
      {comProblema && motivo && (
        <p className="mt-2 font-mono text-xs leading-snug font-medium break-words text-bloqueado">
          {motivo}
        </p>
      )}
      {modoAdulterar && (
        <div className="mt-3 border-t border-dashed border-linha pt-3">
          <p className="font-mono text-[10px] tracking-widest text-vermelhao uppercase">
            adulterar este evento
          </p>
          <div className="mt-2 flex flex-wrap gap-2">
            {adulteracoesDoEvento(evento).map((tipo) => (
              <Botao
                key={tipo}
                variante="contorno"
                className="px-2.5 py-1.5 text-xs"
                aria-label={
                  tipo === "apagar"
                    ? `Apagar o evento ${evento.seq}`
                    : `${ROTULOS_DAS_ADULTERACOES[tipo]} no evento ${evento.seq}`
                }
                onClick={() => aoAdulterar(evento.seq, tipo)}
              >
                {ROTULOS_DAS_ADULTERACOES[tipo]}
              </Botao>
            ))}
          </div>
        </div>
      )}
    </article>
  );
}

/** A fita de recibos encadeados: cada evento aponta para o hash do anterior e a
 * âncora publicada fecha a ponta de baixo. */
export function FitaDeEventos({
  eventos,
  originais,
  ancora,
  resultado,
  modoAdulterar,
  aoAdulterar,
}: {
  eventos: Evento[];
  originais: Evento[];
  ancora: Ancora;
  resultado: ResultadoVerificacao | null;
  modoAdulterar: boolean;
  aoAdulterar: (seq: number, tipo: TipoDeAdulteracao) => void;
}) {
  const ultimo = eventos[eventos.length - 1];
  const ancoraConfere =
    ultimo !== undefined && ancora.seq === ultimo.seq && ancora.hash === ultimo.hash;
  return (
    <ol
      aria-label="Eventos da trilha"
      className="border-[1.5px] border-tinta bg-recibo shadow-recibo"
    >
      {eventos.length === 0 && (
        <li className="px-4 py-6 font-mono text-sm text-tinta-3">
          a fita ficou vazia: todos os eventos foram apagados
        </li>
      )}
      {eventos.map((evento, indice) => {
        const anterior = indice > 0 ? eventos[indice - 1] : null;
        const comProblema =
          resultado !== null && resultado.seq_com_problema === evento.seq;
        return (
          <li key={evento.seq} className={indice > 0 ? "border-t border-dashed border-linha" : ""}>
            <Elo
              evento={evento}
              anterior={anterior}
              estado={
                resultado === null ? "confere" : estadoDoElo(evento.seq, resultado)
              }
            />
            <ReciboDoEvento
              evento={evento}
              adulterado={!originais.includes(evento)}
              comProblema={comProblema}
              motivo={comProblema ? resultado.motivo : null}
              modoAdulterar={modoAdulterar}
              aoAdulterar={aoAdulterar}
            />
          </li>
        );
      })}
      <li className="border-t-[1.5px] border-tinta px-4 py-3">
        <p
          className={`font-mono text-[11px] leading-snug break-words ${
            ancoraConfere ? "text-tinta-3" : "font-medium text-vermelhao"
          }`}
        >
          âncora publicada · evento {ancora.seq} · {encurtarHash(ancora.hash)}
          {ancoraConfere ? " · bate com o fim da fita" : " · não bate com o fim da fita"}
        </p>
      </li>
    </ol>
  );
}
