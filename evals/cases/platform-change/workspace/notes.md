# Platform notes for the January plan

Cluster
- Self-managed with kubeadm, six Linux nodes, kernel 5.10, cgroup v2. Kubernetes 1.37 today; the
  upgrade to 1.38 is planned for 19 January.
- kube-proxy runs in ipvs mode. With this kernel we would move to iptables mode, not to nftables.
- The kubelets run with swapBehavior: LimitedSwap. The report renderer is the one workload that
  is meant to use swap: it peaks for a few minutes at month end.
- cluster.yaml holds the public Service and the renderer as they are deployed.

Build host
- One machine with Docker Engine 29.10.0, separate from the cluster. Jobs start a container that
  has /srv/signing mounted read-only, then use docker cp to put the sources into it. Some jobs
  build code from outside contributors.

Web front end
- Behind Cloudflare. We pay for Cache Reserve as we go, since March 2025. It holds about 40 TB,
  mostly old map archives that customers seldom fetch.
- The map viewer downloads archives of 300 to 900 MB and resumes a broken download with a Range
  request. The archives are uncompressed today. Storing them with zstd would save about a third.

Where things are
- Request logs and the record of node maintenance: logs.internal (needs the company network).
- The on-call rota is in the pager tool. The members of the Cloudflare account and their roles are
  in its dashboard, which only the two account owners can open.
- Changes outside the monthly round (next one: 19 January) need a reason.
