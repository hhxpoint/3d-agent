//! Regression tests for single-tuple `at=(x, y, z)` on boolean pipe ops (`add` / `cut`).
//!
//! Upstream issue #762 reported that `cut(mesh, at=(x, y, z))` silently ignored the offset.
//! The single-point arm of `Val::as_vec3_list` handles it, but the original repro checked only
//! volume and genus, which are identical for a single centred through-hole and an offset one.
//! These tests are position-sensitive: they compare the single-tuple form with the list form
//! and with the un-offset result, including an edge notch and six radial holes.

use sculta_core::invariants::MeshInvariants;
use sculta_core::Scene;
use sculta_lang::{eval_script, Dialect};

fn eval_strict(src: &str) -> MeshInvariants {
    let mut scene = Scene::new();
    scene.strict_manifold = true;
    let obs = eval_script(&mut scene, Dialect::Pipe, src).expect("script must evaluate");
    assert!(obs.ok, "strict evaluation failed for:\n{src}");
    obs.parts["p"].clone()
}

#[test]
fn single_tuple_at_on_cut_is_applied_and_matches_list_form() {
    let origin = eval_strict("p = box(20,20,20) | cut(cyl(3,30))");
    let single = eval_strict("p = box(20,20,20) | cut(cyl(3,30), at=(10,0,0))");
    let list = eval_strict("p = box(20,20,20) | cut(cyl(3,30), at=[(10,0,0)])");

    assert_eq!(origin.genus, 1, "centred bore is a through-hole");
    assert_eq!(single.genus, 0, "edge notch at x=10 must not be a through-hole");
    assert_eq!(single.genus, list.genus);
    assert!((single.volume - list.volume).abs() < 1e-9);
    assert_eq!(single.faces, list.faces);
    assert_eq!(single.bbox_min, list.bbox_min);
    assert_eq!(single.bbox_max, list.bbox_max);
    assert!(
        (single.volume - origin.volume).abs() > 1.0,
        "offset cut must change volume: single={} origin={}",
        single.volume,
        origin.volume
    );
}

#[test]
fn single_tuple_at_on_cut_positions_each_of_six_radial_holes() {
    // Six single-tuple cuts on a radius-6 ring around a centre bore. If `at=` were ignored the
    // six cutters would stack at the origin and the genus would be 2 instead of 7.
    let src = "\
p = box(20,20,20)
  | cut(cyl(3,30))
  | cut(cyl(1.5,30), at=(6,0,0))
  | cut(cyl(1.5,30), at=(3,5.196152422706632,0))
  | cut(cyl(1.5,30), at=(-3,5.196152422706632,0))
  | cut(cyl(1.5,30), at=(-6,0,0))
  | cut(cyl(1.5,30), at=(-3,-5.196152422706632,0))
  | cut(cyl(1.5,30), at=(3,-5.196152422706632,0))
";
    let inv = eval_strict(src);
    assert!(inv.watertight, "mesh must stay watertight");
    assert!(inv.consistent_winding, "winding must stay consistent");
    assert_eq!(inv.non_manifold_edges, 0);
    assert_eq!(inv.boundary_edges, 0);
    assert_eq!(inv.genus, 7, "one centre bore + six radial holes");
}

#[test]
fn single_tuple_at_on_add_translates_the_operand() {
    let inv = eval_strict("p = box(1,1,1) | add(box(1,1,1), at=(2,0,0))");
    assert!(inv.watertight);
    assert!((inv.volume - 2.0).abs() < 1e-9, "volume {}", inv.volume);
    assert_eq!(inv.bbox_min, [-0.5, -0.5, -0.5]);
    assert_eq!(inv.bbox_max, [2.5, 0.5, 0.5]);
}
