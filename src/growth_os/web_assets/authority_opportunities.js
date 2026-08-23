function textElement(tag, value, className) {
  const element = document.createElement(tag);
  element.textContent = String(value ?? '');
  if (className) element.className = className;
  return element;
}

window.renderAuthorityOpportunities = function renderAuthorityOpportunities(data) {
  const root = document.getElementById('opportunities');
  const drafts = document.getElementById('drafts');
  const latest = data && data.items && data.items[0];
  if (!latest || !root || !drafts) return;

  root.replaceChildren(...latest.opportunities.map((opportunity) => {
    const card = document.createElement('article');
    card.className = 'card';
    card.append(
      textElement('strong', `${opportunity.priority}: ${opportunity.referring_domain}`),
      textElement('p', opportunity.explanation),
      textElement('p', opportunity.recommendation),
      textElement(
        'p',
        `${opportunity.observed ? 'observed' : 'inferred'} · confidence ${opportunity.confidence} · ${opportunity.provenance.source_type}`,
        'meta',
      ),
    );
    return card;
  }));

  drafts.replaceChildren(...latest.outreach_drafts.map((draft) => {
    const card = document.createElement('article');
    card.className = 'card';
    card.append(
      textElement('strong', draft.referring_domain),
      textElement('p', draft.brief),
      textElement('p', draft.draft),
      textElement('p', `${draft.risk_label}: ${draft.risk_reason}`, 'meta'),
      textElement('p', draft.send_status, 'meta'),
    );
    return card;
  }));
};
