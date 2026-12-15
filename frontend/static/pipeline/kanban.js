(function () {
  var csrf = document.querySelector('#csrf [name=csrfmiddlewaretoken]').value, dragged = null;
  document.querySelectorAll('.deal[draggable]').forEach(function (card) {
    card.addEventListener('dragstart', function (e) { dragged = card; e.dataTransfer.setData('text/plain', card.dataset.deal); });
  });
  document.querySelectorAll('.col').forEach(function (col) {
    col.addEventListener('dragover', function (e) { e.preventDefault(); col.classList.add('over'); });
    col.addEventListener('dragleave', function () { col.classList.remove('over'); });
    col.addEventListener('drop', function (e) {
      e.preventDefault(); col.classList.remove('over');
      if (!dragged) return;
      var card = dragged, from = card.parentNode;
      col.querySelector('.dropzone').appendChild(card);
      var body = new URLSearchParams({ stage_id: col.dataset.stage });
      fetch('/pipeline/deals/' + card.dataset.deal + '/move/', { method: 'POST', headers: { 'X-CSRFToken': csrf }, body: body })
        .then(function (r) { if (!r.ok) throw new Error(); return r.json(); })
        .then(function () { window.location.reload(); })
        .catch(function () { from.appendChild(card); alert('Could not move the deal. Please try again.'); });
    });
  });
})();
