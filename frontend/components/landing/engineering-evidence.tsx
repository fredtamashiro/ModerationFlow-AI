import Link from "next/link";

import { Card, CardContent } from "@/components/ui/card";

const repository = "https://github.com/fredtamashiro/ModerationFlow-AI";

const practices = [
  {
    title: "Arquitetura com rotas reais",
    status: "Implementado",
    description:
      "O grafo heurístico atende ao fluxo principal. Experimentos LLM ficam fora da rota operacional, conforme a decisão arquitetural.",
    links: [
      { label: "Inspecionar o grafo", href: `${repository}/blob/main/backend/app/moderation/graph/workflow.py` },
      { label: "Ler a decisão arquitetural", href: `${repository}/blob/main/docs/architecture/adr-001-moderation-strategy-decision.md` },
    ],
  },
  {
    title: "Verificação automatizada",
    status: "Em evolução",
    description:
      "O workflow executa verificações de backend e frontend em PRs e pushes. A suíte de testes e sua execução no CI seguem em ampliação.",
    links: [
      { label: "Inspecionar o workflow de CI", href: `${repository}/blob/main/.github/workflows/ci.yml` },
    ],
  },
  {
    title: "Decisão humana auditável",
    status: "Implementado",
    description:
      "Após a análise do grafo, o moderador decide por API. Decisão, status do comentário e feedback são gravados na mesma transação.",
    links: [
      { label: "Ver o serviço de revisão", href: `${repository}/blob/main/backend/app/moderation/service.py` },
      { label: "Explorar a demo somente leitura", href: "/demo/moderation" },
    ],
  },
  {
    title: "Observabilidade com limites",
    status: "Implementado",
    description:
      "Langfuse é opcional e recebe metadados operacionais sem o texto do comentário. O PostgreSQL mantém os registros de auditoria.",
    links: [
      { label: "Ler a política de observabilidade", href: `${repository}/blob/main/docs/observability.md` },
    ],
  },
  {
    title: "Avaliação antes da promoção",
    status: "Implementado",
    description:
      "Estratégias LLM são comparadas offline. O ADR explica por que uma métrica isolada não basta para levá-las ao fluxo principal.",
    links: [
      { label: "Consultar a avaliação", href: `${repository}/blob/main/docs/evaluation.md` },
      { label: "Explorar resultados demonstrativos", href: "/demo/evaluations" },
    ],
  },
] as const;

const linkClassName =
  "inline-flex min-h-10 w-fit items-center rounded-md text-sm font-medium text-[var(--accent-secondary)] underline underline-offset-4 transition hover:text-[var(--foreground)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--accent-secondary)]";

export function EngineeringEvidence() {
  return (
    <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
      {practices.map((practice) => (
        <Card key={practice.title} className="h-full rounded-lg border-[var(--border)] bg-[var(--surface)]">
          <CardContent className="flex h-full flex-col gap-3 p-5">
            <div className="flex flex-wrap items-start justify-between gap-2">
              <h3 className="text-lg font-semibold">{practice.title}</h3>
              <span className="rounded-full border border-[var(--border)] bg-[var(--surface-soft)] px-2.5 py-1 text-xs font-medium text-[var(--foreground)]">
                {practice.status}
              </span>
            </div>
            <p className="text-sm leading-7 text-[var(--muted-foreground)]">
              {practice.description}
            </p>
            <div className="mt-auto flex flex-col items-start gap-1 pt-1">
              {practice.links.map((link) =>
                link.href.startsWith("/") ? (
                  <Link key={link.href} href={link.href} className={linkClassName}>
                    {link.label}
                  </Link>
                ) : (
                  <a
                    key={link.href}
                    href={link.href}
                    target="_blank"
                    rel="noopener noreferrer"
                    className={linkClassName}
                  >
                    {link.label}
                  </a>
                ),
              )}
            </div>
          </CardContent>
        </Card>
      ))}
    </div>
  );
}
