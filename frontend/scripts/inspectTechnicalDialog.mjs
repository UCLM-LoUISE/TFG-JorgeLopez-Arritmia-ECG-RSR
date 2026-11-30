export function expandTechnicalSection(evaluate, sectionSelector) {
  return evaluate(`(() => {
    const section = document.querySelector(${JSON.stringify(sectionSelector)});
    if (!section) throw Error("Missing technical section: " + ${JSON.stringify(sectionSelector)});
    for (const group of document.querySelectorAll('.technical-dialog details')) {
      if (group.contains(section) && !group.open) group.querySelector(':scope > summary').click();
    }
  })()`);
}

export async function inspectTechnicalDialog(evaluate, waitFor, expression) {
  await evaluate(`document.querySelector('button[aria-label="Información técnica"]').click()`);
  await waitFor("document.querySelector('.technical-dialog').open");
  try {
    await expandTechnicalSection(evaluate, '.inference-technical-details');
    return await evaluate(expression);
  } finally {
    await evaluate(`document.querySelector('button[aria-label="Cerrar Información técnica"]').click()`);
    await waitFor("!document.querySelector('.technical-dialog').open");
  }
}
