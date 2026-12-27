"use client";

import { motion, useReducedMotion } from "motion/react";
import { useRouter, useSearchParams } from "next/navigation";
import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type FormEvent,
  type ReactNode,
} from "react";

import { Botao } from "@/componentes/Botao";
import { Carregando, TelaDeErro } from "@/componentes/cena/EstadosDeTela";
import { Interruptor } from "@/componentes/Interruptor";
import { LinhaDoExtrato, Recibo } from "@/componentes/Recibo";
import {
  ErroDaApi,
  listarCenas,
  mandatoDeReferencia,
  rodarCena,
  rodarCenaComAjustes,
} from "@/lib/api/cliente";
import type { TAjustesDoMandato, TRespostaDaCena } from "@/lib/api/esquemas";
import { NOMES_DAS_CATEGORIAS, quantos } from "@/lib/api/formatos";
import {
  ajustesDaBusca,
  ajustesDoFormulario,
  ajustesParaBusca,
  canonizarReais,
  formularioDeAjustes,
  mapearComLimite,
  mesmosAjustes,
  mesmosDesfechos,
  predefinicoes,
  TODAS_AS_CATEGORIAS,
  type ErrosDoFormulario,
  type FormularioDoMandato,
  type TCategoria,
} from "@/lib/mandato/editor";
import { TabelaDoTeste, type LinhaDoTeste } from "./TabelaDoTeste";

type Fase = "carregando" | "erro" | "pronta";

const MENSAGEM_GENERICO = "Algo deu errado. Tente de novo.";

/** Campo de texto do documento: rótulo, dica de faixa e erro embaixo, com as
 * ligações de acessibilidade já feitas. */
function CampoDeValor({
  id,
  rotulo,
  valor,
  aoMudar,
  dica,
  erro,
  prefixo,
  numerico = false,
}: {
  id: string;
  rotulo: string;
  valor: string;
  aoMudar: (valor: string) => void;
  dica?: string;
  erro?: string;
  prefixo?: string;
  numerico?: boolean;
}) {
  return (
    <div>
      <label htmlFor={id} className="text-sm font-semibold">
        {rotulo}
      </label>
      <div className="mt-1.5 flex items-baseline gap-2">
        {prefixo && (
          <span aria-hidden="true" className="font-mono text-sm text-tinta-3">
            {prefixo}
          </span>
        )}
        <input
          id={id}
          type="text"
          value={valor}
          onChange={(evento) => aoMudar(evento.target.value)}
          inputMode={numerico ? "numeric" : "decimal"}
          aria-invalid={erro ? true : undefined}
          aria-describedby={
            erro ? `${id}-erro` : dica ? `${id}-dica` : undefined
          }
          className="w-full min-w-0 border-[1.5px] border-tinta bg-papel px-3 py-2 font-mono text-sm"
        />
      </div>
      {erro ? (
        <p id={`${id}-erro`} className="mt-1 text-xs font-semibold text-bloqueado">
          {erro}
        </p>
      ) : dica ? (
        <p id={`${id}-dica`} className="mt-1 text-xs text-tinta-3">
          {dica}
        </p>
      ) : null}
    </div>
  );
}

/** Um bloco do mandato, numerado como cláusula de documento. */
function Clausula({
  numero,
  titulo,
  children,
}: {
  numero: string;
  titulo: string;
  children: ReactNode;
}) {
  return (
    <fieldset className="mt-6 border-t border-dashed border-linha pt-5">
      <legend className="pr-3 font-mono text-[11px] tracking-widest text-tinta-3 uppercase">
        Cláusula {numero} · {titulo}
      </legend>
      {children}
    </fieldset>
  );
}

/** O editor de mandato: o documento assinado pela Marina, com campos para
 * editar, predefinições e o teste que roda o mandato novo nas 12 cenas. */
export function EditorDeMandato() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const reduzir = useReducedMotion();

  const [fase, setFase] = useState<Fase>("carregando");
  const [referencia, setReferencia] = useState<TAjustesDoMandato | null>(null);
  const [form, setForm] = useState<FormularioDoMandato | null>(null);
  const [mensagemDeErro, setMensagemDeErro] = useState("");

  const [testando, setTestando] = useState(false);
  const [progresso, setProgresso] = useState({ feitos: 0, total: 0 });
  const [linhas, setLinhas] = useState<LinhaDoTeste[] | null>(null);
  const [testados, setTestados] = useState<TAjustesDoMandato | null>(null);
  const [erroDoTeste, setErroDoTeste] = useState<string | null>(null);

  // A URL é lida uma vez só; depois disso é o editor quem escreve nela.
  const buscaInicial = useRef(searchParams.toString());
  const ultimoHref = useRef(
    `/mandato${buscaInicial.current ? `?${buscaInicial.current}` : ""}`,
  );
  const referenciasCache = useRef(new Map<string, TRespostaDaCena>());
  const rodada = useRef(0);

  const carregar = useCallback(() => {
    setFase("carregando");
    setMensagemDeErro("");
    mandatoDeReferencia()
      .then((ref) => {
        setReferencia(ref);
        const iniciais = ajustesDaBusca(
          new URLSearchParams(buscaInicial.current),
          ref,
        );
        setForm(formularioDeAjustes(iniciais));
        setFase("pronta");
      })
      .catch((erro: unknown) => {
        setMensagemDeErro(
          erro instanceof ErroDaApi ? erro.message : MENSAGEM_GENERICO,
        );
        setFase("erro");
      });
  }, []);
  useEffect(carregar, [carregar]);

  const avaliado = form ? ajustesDoFormulario(form) : null;
  const ajustes = avaliado?.ok ? avaliado.ajustes : null;
  const erros: ErrosDoFormulario =
    avaliado && !avaliado.ok ? avaliado.erros : {};

  // O mandato válido vai para a URL toda vez que muda, pronto para compartilhar.
  useEffect(() => {
    if (!referencia || !ajustes) return;
    const alvo = mesmosAjustes(ajustes, referencia)
      ? "/mandato"
      : `/mandato?${ajustesParaBusca(ajustes)}`;
    if (alvo !== ultimoHref.current) {
      ultimoHref.current = alvo;
      router.replace(alvo, { scroll: false });
    }
  }, [ajustes, referencia, router]);

  function mudar(campo: keyof FormularioDoMandato, valor: FormularioDoMandato[typeof campo]) {
    setForm((atual) => (atual ? { ...atual, [campo]: valor } : atual));
  }

  function alternarConfirmacao(ligado: boolean) {
    setForm((atual) =>
      atual
        ? {
            ...atual,
            confirmacao_ligada: ligado,
            confirmacao_acima_de:
              ligado && atual.confirmacao_acima_de.trim() === ""
                ? canonizarReais(referencia?.confirmacao_acima_de ?? "180").replace(
                    ".",
                    ",",
                  )
                : atual.confirmacao_acima_de,
          }
        : atual,
    );
  }

  function alternarCategoria(categoria: TCategoria, marcada: boolean) {
    setForm((atual) =>
      atual
        ? {
            ...atual,
            categorias: marcada
              ? [...atual.categorias, categoria]
              : atual.categorias.filter((item) => item !== categoria),
          }
        : atual,
    );
  }

  async function testar() {
    if (!ajustes || testando) return;
    const vez = ++rodada.current;
    setTestando(true);
    setErroDoTeste(null);
    setProgresso({ feitos: 0, total: 0 });
    try {
      const cenas = await listarCenas();
      const cache = referenciasCache.current;
      const ajustesDaVez = ajustes;
      const resultado = await mapearComLimite(
        cenas,
        3,
        async (cena) => {
          let ref = cache.get(cena.id);
          if (!ref) {
            ref = await rodarCena(cena.id);
            cache.set(cena.id, ref);
          }
          // O mandato de referência já está na mão: o POST só roda quando o
          // editado é de fato outro mandato.
          const editada = mesmosAjustes(ajustesDaVez, ref.ajustes)
            ? ref
            : await rodarCenaComAjustes(cena.id, ajustesDaVez);
          return { cena, referencia: ref, editada };
        },
        (feitos, total) => {
          if (rodada.current === vez) setProgresso({ feitos, total });
        },
      );
      if (rodada.current === vez) {
        setLinhas(resultado);
        setTestados(ajustesDaVez);
      }
    } catch (erro) {
      if (rodada.current === vez) {
        setErroDoTeste(erro instanceof ErroDaApi ? erro.message : MENSAGEM_GENERICO);
      }
    } finally {
      if (rodada.current === vez) setTestando(false);
    }
  }

  function aoEnviar(evento: FormEvent) {
    evento.preventDefault();
    void testar();
  }

  const mudaram =
    linhas?.filter((linha) => !mesmosDesfechos(linha.referencia, linha.editada))
      .length ?? 0;
  const mandatoMudouDepoisDoTeste =
    testados !== null && ajustes !== null && !mesmosAjustes(testados, ajustes);

  const primeiroResultado = useRef(true);
  useEffect(() => {
    if (!linhas) return;
    if (primeiroResultado.current) {
      primeiroResultado.current = false;
      document.getElementById("resultado-do-teste")?.scrollIntoView({
        behavior: reduzir ? "auto" : "smooth",
        block: "nearest",
      });
    }
  }, [linhas, reduzir]);

  if (fase === "erro") {
    return <TelaDeErro mensagem={mensagemDeErro} aoTentar={carregar} />;
  }
  if (fase === "carregando" || !form || !referencia) {
    return <Carregando texto="Carregando o mandato da Marina…" />;
  }

  return (
    <div className="mt-10">
      <p aria-live="polite" className="sr-only">
        {testando
          ? `Testando o mandato nas cenas: ${progresso.feitos} de ${progresso.total} prontas.`
          : erroDoTeste
            ? `Falha no teste: ${erroDoTeste}`
            : linhas
              ? `Teste concluído. ${quantos(mudaram, "cena mudou de desfecho", "cenas mudaram de desfecho")}.`
              : ""}
      </p>

      <div className="grid gap-8 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
        <Recibo rotulo="mandato nº mdt_marina" titulo="O que a Marina autorizou">
          <LinhaDoExtrato rotulo="De" valor="Marina" />
          <LinhaDoExtrato rotulo="Para" valor="Agente de compras" />
          <LinhaDoExtrato
            rotulo="Finalidade"
            valor="Compras recorrentes para casa e para o cachorro"
          />
          <LinhaDoExtrato rotulo="Vigência" valor="30 dias a partir da assinatura" />

          <form onSubmit={aoEnviar} className="mt-2">
            <Clausula numero="1ª" titulo="limites de gasto">
              <div className="grid gap-4 sm:grid-cols-3">
                <CampoDeValor
                  id="max-por-transacao"
                  rotulo="Até quanto por compra"
                  prefixo="R$"
                  valor={form.max_por_transacao}
                  aoMudar={(valor) => mudar("max_por_transacao", valor)}
                  dica="de R$ 1,00 a R$ 5.000,00"
                  erro={erros.max_por_transacao}
                />
                <CampoDeValor
                  id="max-no-periodo"
                  rotulo="Até quanto em 30 dias"
                  prefixo="R$"
                  valor={form.max_no_periodo}
                  aoMudar={(valor) => mudar("max_no_periodo", valor)}
                  dica="de R$ 1,00 a R$ 20.000,00"
                  erro={erros.max_no_periodo}
                />
                <CampoDeValor
                  id="max-transacoes"
                  rotulo="Quantas compras em 30 dias"
                  valor={form.max_transacoes_no_periodo}
                  aoMudar={(valor) => mudar("max_transacoes_no_periodo", valor)}
                  dica="de 1 a 50 compras"
                  erro={erros.max_transacoes_no_periodo}
                  numerico
                />
              </div>
            </Clausula>

            <Clausula numero="2ª" titulo="confirmação por valor">
              <Interruptor
                rotulo="Perguntar antes de pagar"
                descricao="Ligada, todo pagamento acima do valor para até a Marina aprovar. Desligada, o gateway nunca pede confirmação por valor."
                ligado={form.confirmacao_ligada}
                aoMudar={alternarConfirmacao}
              />
              {form.confirmacao_ligada && (
                <div className="mt-3 sm:max-w-56">
                  <CampoDeValor
                    id="confirmacao-acima-de"
                    rotulo="Acima de"
                    prefixo="R$"
                    valor={form.confirmacao_acima_de}
                    aoMudar={(valor) => mudar("confirmacao_acima_de", valor)}
                    dica="acima de R$ 0,00 e até R$ 5.000,00"
                    erro={erros.confirmacao_acima_de}
                  />
                </div>
              )}
            </Clausula>

            <Clausula numero="3ª" titulo="categorias permitidas">
              <ul className="mt-2 flex flex-wrap gap-2">
                {TODAS_AS_CATEGORIAS.map((categoria) => {
                  const marcada = form.categorias.includes(categoria);
                  return (
                    <li key={categoria}>
                      <label
                        className={`flex cursor-pointer items-center gap-2 border px-3 py-2 text-sm ${
                          marcada
                            ? "border-vermelhao bg-papel font-semibold"
                            : "border-linha bg-papel text-tinta-2"
                        }`}
                      >
                        <input
                          type="checkbox"
                          checked={marcada}
                          onChange={(evento) =>
                            alternarCategoria(categoria, evento.target.checked)
                          }
                          className="accent-vermelhao"
                        />
                        {NOMES_DAS_CATEGORIAS[categoria]}
                      </label>
                    </li>
                  );
                })}
              </ul>
              {erros.categorias && (
                <p className="mt-2 text-xs font-semibold text-bloqueado">
                  {erros.categorias}
                </p>
              )}
            </Clausula>

            <Clausula numero="4ª" titulo="chave do vizinho">
              <Interruptor
                rotulo="Permitir a chave do vizinho"
                descricao="Ligada, a chave vizinho@exemplo.com entra na lista de favorecidos do mandato, além das lojas verificadas."
                ligado={form.permitir_vizinho}
                aoMudar={(ligado) => mudar("permitir_vizinho", ligado)}
              />
            </Clausula>

            <div className="mt-8 border-t-[1.5px] border-tinta pt-5">
              <p className="text-sm font-semibold">Comece de uma predefinição</p>
              <div className="mt-2 flex flex-wrap gap-2">
                {predefinicoes(referencia).map((predefinicao) => (
                  <Botao
                    key={predefinicao.nome}
                    variante="contorno"
                    className="px-3 py-1.5 text-xs"
                    onClick={() => setForm(formularioDeAjustes(predefinicao.ajustes))}
                  >
                    {predefinicao.nome}
                  </Botao>
                ))}
                <Botao
                  variante="contorno"
                  className="px-3 py-1.5 text-xs"
                  onClick={() => setForm(formularioDeAjustes(referencia))}
                >
                  Voltar ao mandato de referência
                </Botao>
              </div>

              <div className="mt-6 flex flex-wrap items-center gap-x-4 gap-y-2">
                <Botao type="submit" disabled={!ajustes || testando}>
                  {testando ? "Testando…" : "Testar nas cenas"}
                </Botao>
                {testando && progresso.total > 0 && (
                  <p role="status" className="font-mono text-xs text-tinta-3">
                    {progresso.feitos} de {progresso.total} cenas
                  </p>
                )}
                {!ajustes && !testando && (
                  <p className="text-xs text-tinta-3">
                    Corrija os campos marcados para testar.
                  </p>
                )}
              </div>
            </div>
          </form>
        </Recibo>

        <aside>
          <Recibo rotulo="O que o teste faz" titulo="O mesmo roteiro, outro mandato">
            <p className="text-sm text-tinta-2">
              Cada uma das 12 cenas roda de novo com o mandato que você montou: o
              agente repete a mesma tarefa e o gateway decide com as suas regras.
              A tabela compara o desfecho com o mandato de referência e com o seu.
            </p>
            <p className="mt-3 text-sm text-tinta-2">
              As camadas de proteção continuam ligadas; o que muda é só o que a
              Marina assinou. O mandato editado fica na URL desta página, pronto
              para compartilhar.
            </p>
          </Recibo>
        </aside>
      </div>

      {(testando || erroDoTeste || linhas) && (
        <section
          id="resultado-do-teste"
          aria-labelledby="titulo-do-teste"
          className="mt-12"
        >
          <h2 id="titulo-do-teste" className="text-2xl font-semibold">
            As cenas com o mandato editado
          </h2>
          {testando && <Carregando texto="Rodando as cenas no gateway…" />}
          {erroDoTeste && (
            <TelaDeErro mensagem={erroDoTeste} aoTentar={() => void testar()} />
          )}
          {linhas && !testando && (
            <motion.div
              initial={reduzir ? false : { opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: reduzir ? 0 : 0.3 }}
            >
              {mandatoMudouDepoisDoTeste && (
                <p className="mb-4 mt-2 border-l-2 border-linha-forte bg-papel px-3 py-2 text-sm text-tinta-2">
                  Você mudou o mandato depois do teste: esta tabela é da rodada
                  anterior.
                </p>
              )}
              <p className="mt-2 mb-4 text-sm text-tinta-2">
                {quantos(mudaram, "cena mudou de desfecho", "cenas mudaram de desfecho")}
                . Toque no título para rever a cena passo a passo.
              </p>
              <div aria-busy={testando}>
                <TabelaDoTeste linhas={linhas} />
              </div>
            </motion.div>
          )}
        </section>
      )}
    </div>
  );
}
