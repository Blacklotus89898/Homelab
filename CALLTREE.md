# Call tree

Edges: solid = resolved, `?` = guessed by name, `??` = ambiguous, grey = unresolved or library.

| Entry point | Functions | Cut off |
|---|---:|---:|
| [`packages/app/src/index.tsx::<module>`](#packagesappsrcindextsxmodule) | 12 | 0 |
| [`packages/backend/src/index.ts::<module>`](#packagesbackendsrcindextsmodule) | 6 | 0 |

## `packages/app/src/index.tsx::<module>`

12 functions, 11 calls

```mermaid
flowchart LR
  subgraph g0["packages/app/src/index.tsx"]
    n0["index.tsx<br/><small>module</small>"]
  end
  subgraph g1["packages/app/src/App.tsx"]
    n1["App.tsx<br/><small>module</small>"]
  end
  subgraph g2["packages/app/src/modules/nav/index.ts"]
    n2["index.ts<br/><small>module</small>"]
  end
  subgraph g3["packages/app/src/modules/petal/index.tsx"]
    n3["index.tsx<br/><small>module</small>"]
  end
  subgraph g4["packages/app/src/modules/nav/Sidebar.tsx"]
    n4["Sidebar.tsx<br/><small>module</small>"]
  end
  subgraph g5["packages/app/src/modules/petal/PetalPipelinePicker.tsx"]
    n5["PetalPipelinePicker.tsx<br/><small>module</small>"]
  end
  subgraph g6["packages/app/src/modules/petal/PetalRunsCard.tsx"]
    n6["PetalRunsCard<br/><small>packages/app/src/modules/petal/PetalRunsCard.tsx:60</small>"]
    n8["StatusLabel<br/><small>packages/app/src/modules/petal/PetalRunsCard.tsx:40</small>"]
    n9["startedBy<br/><small>packages/app/src/modules/petal/PetalRunsCard.tsx:55</small>"]
  end
  subgraph g7["packages/app/src/modules/nav/SidebarLogo.tsx"]
    n7["SidebarLogo<br/><small>packages/app/src/modules/nav/SidebarLogo.tsx:24</small>"]
  end
  subgraph g8["packages/app/src/modules/nav/LogoFull.tsx"]
    n10["LogoFull<br/><small>packages/app/src/modules/nav/LogoFull.tsx:11</small>"]
  end
  subgraph g9["packages/app/src/modules/nav/LogoIcon.tsx"]
    n11["LogoIcon<br/><small>packages/app/src/modules/nav/LogoIcon.tsx:11</small>"]
  end
  n0 --> n1
  n1 --> n2
  n1 --> n3
  n2 --> n4
  n3 --> n5
  n3 --> n6
  n4 --> n7
  n6 --> n8
  n6 --> n9
  n7 --> n10
  n7 --> n11
  classDef faint fill:#eee,stroke:#bbb,color:#777
```

## `packages/backend/src/index.ts::<module>`

6 functions, 5 calls

```mermaid
flowchart LR
  subgraph g0["packages/backend/src/index.ts"]
    n0["index.ts<br/><small>module</small>"]
  end
  subgraph g1["packages/backend/src/modules/petal.ts"]
    n1["petal.ts<br/><small>module</small>"]
    n2["register<br/><small>packages/backend/src/modules/petal.ts:174</small>"]
    n3["init<br/><small>packages/backend/src/modules/petal.ts:181</small>"]
    n4["createPetalRunAction<br/><small>packages/backend/src/modules/petal.ts:58</small>"]
    n5["handler<br/><small>packages/backend/src/modules/petal.ts:103</small>"]
  end
  n0 --> n1
  n1 -.->|registers| n2
  n2 -.->|registers| n3
  n3 --> n4
  n4 -.->|registers| n5
  classDef faint fill:#eee,stroke:#bbb,color:#777
```
