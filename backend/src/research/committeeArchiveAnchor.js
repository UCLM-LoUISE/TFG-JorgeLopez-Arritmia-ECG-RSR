// Local integrity baseline, independently compared with the preserved original
// ZIP during closure. These hashes are NOT signatures or third-party attestation.
// Trust requires this code to remain trusted; changing the archive and its own
// checksums together cannot replace this baseline. Never accept a trust anchor
// from HTTP parameters or environment variables.
module.exports = Object.freeze({
  manifest: 'b4ddf3827b8ac3a5f6fa8253c3ab45c592c3d04aefa4d43ccd7901871fc0be80',
  cohort: '07d4a57f4a8e0f525c250bf6c4c54c7263f444ab0f367ee8c83b83407514405e',
  protocol: '8d3d42300348e71d9f677934b6d387bffa6cc3dac7c3a3ecf886aacdce742ee6',
  index: '705fc4b6054e0642725d18d9257bc66edbba3f39fa157e919f42ba71359c9167',
  files: Object.freeze({
    'freeze-receipt.json': '0afa59ad97082bab9ed99a5d16dcc46a5c2b2257a98216ce145da0919b2a917e',
    'audit-receipt.json': 'ee0224f62d7c6b763531217a1da2bfe1b193c828340d09b86ccf6859b93e7668',
    'manifest.json': 'b3d5dbaba556f2c9a4956396296d26ec3399edf982c0a8626f206890d3d4d384',
    'cohort.json': 'dbc05d498aef938d538444fc4c802d58631b444b6749678c99d2eba78930670f',
    'calibrators.json': '87549ac30167f86143721f8017f77d3a21f2fa9520fe1c3742e15801601a9f6f',
    'evaluations.json': 'd6fd02b6eccfb10c56d3ae27edb29282abf9ea78f9fa119582f19fa6937ec846',
    'audit.json': '0e76a2285039bc03327bb041fd0a4f3494e3cd4749eb044efb56cd60325b5f18',
    'candidates.json': '5a83414d297b1d71f05e4fd9ef2061092ca99fd219b3b9d8822384c24ffe6502',
    'ledger.json': '2cfd005be7d2e3082be28b3d07fd0b2f55f5f4dadb63a3fd4e4f2df35cebd1ce',
    'summary.json': '0f60e0d993b4a00fc2992b11972d1a278bbc5e2b5c01657246543f24b04dc6cc'
  })
});
