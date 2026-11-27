// Panels for capabilities the workbench does not offer yet.
export function UnavailablePanels() {
  return (
    <>
      <div className="panel" id="inspection">
        <h2>Inspection</h2>
        <p>Common inspection panels are not available yet.</p>
        <p>
          Ontology registration, retention and lineage inspection are not
          available yet.
        </p>
      </div>
      <details className="panel" id="activity">
        <summary>Activity</summary>
        <p>Command receipts, status, jobs and budgets are not available yet.</p>
      </details>
    </>
  );
}
