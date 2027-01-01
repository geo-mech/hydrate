"""SeepageTopology 的回归：建图、查询、增删、与 Seepage 之间的拷入拷出。

运行 python -m unittest zmlx.demos.operators.test_seepage_topology。

Created by ZCode, 2026-12-31
Modified by Codex, 2027-01-01: Cover solver reuse after rewiring and invalid graph indices.
"""

import os
import tempfile
import unittest

import numpy as np

from zmlx import Seepage, SeepageTopology


def chain_topology(n):
    """n 个 node 的链：0-1-2-...-(n-1)。"""
    return SeepageTopology.from_links(np.arange(n - 1), np.arange(1, n))


def chain_model(n):
    """n 个 Cell 的链，与 chain_topology 同构。"""
    m = Seepage()
    for _ in range(n):
        m.add_cell()
    for i in range(1, n):
        m.add_face(i - 1, i)
    return m


class TestBuild(unittest.TestCase):
    def test_empty_links_and_node_range(self):
        """Build isolated nodes and reject counts that wrap in size_t.

        Created by Codex, 2027-01-01
        """
        t = SeepageTopology.from_links([], [], node_number=3)
        self.assertEqual((t.node_number, t.link_number), (3, 0))
        with self.assertRaises(ValueError):
            SeepageTopology.from_links([0], [1], node_number=2 ** 64 + 2)

    def test_from_links_and_defaults(self):
        t = SeepageTopology.from_links([0, 1, 2], [1, 2, 0])
        self.assertEqual((t.node_number, t.link_number), (3, 3))
        self.assertAlmostEqual(t.coord_number, 2.0)
        first, second = t.get_links()
        np.testing.assert_array_equal(first, [0, 1, 2])
        np.testing.assert_array_equal(second, [1, 2, 0])

    def test_isolated_nodes_need_explicit_count(self):
        t = SeepageTopology.from_links([0], [1], node_number=5)
        self.assertEqual(t.node_number, 5)
        self.assertEqual(t.get_node_adj(4)[0].size, 0)
        self.assertEqual(t.get_node_link_number(4), 0)

    def test_empty(self):
        t = SeepageTopology()
        self.assertTrue(t.empty())
        self.assertEqual((t.node_number, t.link_number, t.coord_number), (0, 0, 0.0))

    def test_input_errors(self):
        with self.assertRaises(ValueError):
            SeepageTopology.from_links([0, 1], [1])          # length mismatch
        with self.assertRaises(ValueError):
            SeepageTopology.from_links([0], [-1])            # negative
        with self.assertRaises(ValueError):
            SeepageTopology.from_links([0.0], [1.0])        # not integer
        with self.assertRaises(ValueError):
            SeepageTopology.from_links([0, 2], [1, 3], node_number=3)  # count too small

    def test_duplicate_links_are_merged(self):
        t = SeepageTopology.from_links([0, 0], [1, 1])
        self.assertEqual(t.link_number, 1)


class TestQuery(unittest.TestCase):
    def setUp(self):
        self.t = chain_topology(5)

    def test_adjacency_matches_chain(self):
        nodes, links = self.t.get_node_adj(2)
        np.testing.assert_array_equal(nodes, [1, 3])
        np.testing.assert_array_equal(links, [1, 2])
        self.assertEqual(self.t.get_node_link_number(0), 1)
        self.assertEqual(self.t.get_node_link_number(4), 1)

    def test_get_link_and_get_link_id(self):
        self.assertEqual(self.t.get_link(1), (1, 2))
        self.assertEqual(self.t.get_link_id(1, 2), 1)
        self.assertEqual(self.t.get_link_id(2, 1), 1)      # symmetric
        self.assertEqual(self.t.get_link_id(0, 4), -1)     # not adjacent
        self.assertEqual(self.t.get_link_id(2, 2), -1)     # self
        self.assertEqual(self.t.get_link_id(0, 9), -1)     # out of range
        with self.assertRaises(RuntimeError):
            self.t.get_link(99)

    def test_invalid_node(self):
        with self.assertRaises(RuntimeError):
            self.t.get_node_adj(99)
        with self.assertRaises(RuntimeError):
            self.t.get_node_link_number(99)


class TestModify(unittest.TestCase):
    def test_invalid_link_preserves_graph(self):
        """Invalid endpoints must never reach the native auto-resize path.

        Created by Codex, 2027-01-01
        """
        t = chain_topology(3)
        for bad in (-1, 2 ** 64 - 1, 2 ** 64):
            self.assertEqual(t.link(bad, 2), -1)
            self.assertEqual(t.link(0, bad), -1)
            self.assertEqual(t.add_link(bad, 2), -1)
            self.assertEqual(t.get_link_id(bad, 1), -1)
            with self.assertRaises(RuntimeError):
                t.get_link(bad)
            with self.assertRaises(RuntimeError):
                t.get_node_adj(bad)
            self.assertEqual(t.remove_node(bad), [])
            self.assertEqual(t.remove_link(bad), [])
            self.assertEqual((t.node_number, t.link_number), (3, 2))
            self.assertEqual(t.get_link(0), (0, 1))
            self.assertEqual(t.get_link(1), (1, 2))

    def test_add_and_link(self):
        t = SeepageTopology()
        a, b = t.add_node(), t.add_node()
        self.assertEqual((a, b), (0, 1))
        self.assertEqual(t.add_link(a, b), 0)
        self.assertEqual(t.add_link(a, b), 0)              # existing
        self.assertEqual(t.add_link(a, a), -1)             # self
        self.assertEqual(t.add_link(a, 7), -1)             # missing node
        self.assertEqual(t.node_number, 2)                 # add_link never creates
        self.assertEqual(t.link(2, 3), 1)                  # link() creates nodes
        self.assertEqual(t.node_number, 4)

    def test_remove_link_reports_moves(self):
        t = chain_topology(4)            # links 0:(0,1) 1:(1,2) 2:(2,3)
        opers = t.remove_link(0)         # last (2) moves into slot 0
        self.assertEqual(opers, [('copy_back', 0), ('pop_back', 0)])
        self.assertEqual(t.link_number, 2)
        self.assertEqual(t.get_link(0), (2, 3))
        self.assertEqual(t.get_link_id(0, 1), -1)
        self.assertEqual(t.remove_link(1), [('pop_back', 0)])    # removing the last one: no move
        self.assertEqual(t.remove_link(99), [])

    def test_remove_links_of_node(self):
        t = chain_topology(4)
        opers = t.remove_links_of_node(1)
        self.assertEqual(len(opers), 4)                       # two links, 2 opers each
        self.assertEqual(t.link_number, 1)
        self.assertEqual(t.get_node_link_number(1), 0)
        self.assertEqual(t.remove_links_of_node(99), [])

    def test_remove_node_only_when_isolated(self):
        t = chain_topology(3)
        self.assertEqual(t.remove_node(2), [])                # linked: untouched
        self.assertEqual(t.node_number, 3)
        t.remove_links_of_node(2)                             # isolate the last node
        self.assertEqual(t.remove_node(2), [('pop_back', 0)])
        self.assertEqual(t.node_number, 2)
        t = chain_topology(4)
        t.remove_links_of_node(0)                             # isolate the first node
        self.assertEqual(t.remove_node(0), [('copy_back', 0), ('pop_back', 0)])    # last moves
        self.assertEqual(t.node_number, 3)

    def test_clear(self):
        t = chain_topology(3)
        t.clear()
        self.assertTrue(t.empty())


class TestSeepage(unittest.TestCase):
    def test_rewire_after_flow_and_heat(self):
        """Disconnect the only hot, pressurized cell after warming both caches.

        Created by Codex, 2027-01-01
        """
        m = Seepage()
        for _ in range(3):
            m.add_cell()
        m.add_face(0, 1)
        for endpoints in ((0, 1), (1, 2)):
            if endpoints == (1, 2):
                m.set_topology(SeepageTopology.from_links([1], [2], node_number=3))
            for i in range(3):
                cell = m.get_cell(i)
                cell.set_pore(p=1e6, v=1.0, dp=1e6, dv=0.1)
                cell.fluid_number = 1
                fluid = cell.get_fluid(0)
                fluid.vis = 0.001
                fluid.vol = cell.p2v(2e6 if i == 0 else 1e6)
                cell.set_attr(0, 400.0 if i == 0 else 300.0)
                cell.set_attr(1, 1.0)
            m.get_face(0).cond = 1e-12
            m.get_face(0).set_attr(0, 1.0)
            m.iterate(dt=100.0)
            m.iterate_thermal(dt=1.0, ca_t=0, ca_mc=1, fa_g=0)
            volumes = [m.get_cell(i).get_fluid(0).vol for i in range(3)]
            temps = [m.get_cell(i).get_attr(0) for i in range(3)]
            if endpoints == (0, 1):
                self.assertGreater(volumes[1], 1.0)
                self.assertGreater(temps[1], 300.0)
            else:
                np.testing.assert_allclose(volumes, [1.1, 1., 1.], atol=1e-12, rtol=0)
                np.testing.assert_allclose(temps, [400., 300., 300.], atol=1e-10, rtol=0)

    def test_copy_matches_model_adjacency(self):
        m = chain_model(6)
        t = m.get_topology()
        self.assertIsInstance(t, SeepageTopology)
        self.assertEqual((t.node_number, t.link_number), (m.cell_number, m.face_number))
        for i in range(m.cell_number):
            c = m.get_cell(i)
            nodes, links = t.get_node_adj(i)
            self.assertEqual(list(nodes), [c.get_cell(j).index for j in range(c.cell_number)])
            self.assertEqual(list(links), [c.get_face(j).index for j in range(c.face_number)])

    def test_copy_is_independent(self):
        m = chain_model(3)
        t = m.get_topology()
        t.clear()
        self.assertEqual(m.face_number, 2)                  # model untouched

    def test_round_trip_is_identical(self):
        m = chain_model(5)
        t = m.get_topology()
        m.set_topology(t)
        t2 = m.get_topology()
        for a, b in zip(t.get_links(), t2.get_links()):
            np.testing.assert_array_equal(a, b)
        for i in range(5):
            np.testing.assert_array_equal(t.get_node_adj(i)[0], t2.get_node_adj(i)[0])

    def test_set_replaces_connectivity(self):
        m = chain_model(4)
        m.set_topology(SeepageTopology.from_links([3, 2, 1], [2, 1, 0]))   # reversed chain
        self.assertEqual(m.get_cell(0).face_number, 1)
        self.assertEqual(m.get_cell(0).get_face(0).index, 2)
        self.assertEqual(m.get_cell(0).get_cell(0).index, 1)

    def test_set_resets_cell_and_face_data(self):
        """The kernel's data_ty::set_topology resets every cell and face to its
        default: fluids, pore and face properties are cleared. The export does
        not change this; the test pins it so a silent change would be noticed."""
        m = chain_model(4)
        c = m.get_cell(0)
        c.fluid_number = 1
        c.get_fluid(0).vol = 1.0
        c.set_pore(p=1.0e6, v=1.0, dp=1.0e6, dv=1.0e-8)
        for i in range(m.face_number):
            m.get_face(i).cond = 1.0e-12
        m.set_topology(m.get_topology())                  # same connectivity, valid counts
        self.assertEqual(m.get_cell(0).fluid_number, 0)   # fluids cleared
        self.assertEqual(m.get_face(0).cond, 0.0)         # face data cleared
        self.assertEqual(m.face_number, 3)                # but the connectivity is in place

    def test_set_rejects_size_mismatch(self):
        m = chain_model(4)
        before = m.get_topology().get_links()
        for bad in (SeepageTopology.from_links([0], [1]), chain_topology(5)):   # 4 nodes / 3 links would fit
            with self.assertRaises(RuntimeError):
                m.set_topology(bad)
        for a, b in zip(before, m.get_topology().get_links()):
            np.testing.assert_array_equal(a, b)              # model unchanged

    def test_type_checks(self):
        m = chain_model(2)
        with self.assertRaises(TypeError):
            m.set_topology('not a topology')


class TestModule(unittest.TestCase):
    def test_uses_main_kernel_library(self):
        """The topology binding shares zml.dll with Seepage (merged back from the
        separate seepage_topology library on 2026-12-31)."""
        from zmlx.exts import _seepage_topology
        from zmlx.exts._dll import core as main_core
        self.assertIs(_seepage_topology.core, main_core)
        self.assertTrue(main_core.has_dll())
        for name in ('new_seepage', 'pnw_topology_create', 'seepage_get_topology'):
            self.assertTrue(hasattr(main_core.dll, name), name)
        self.assertFalse(os.path.exists(os.path.join(
            os.path.dirname(_seepage_topology.__file__), 'seepage_topology.dll')))
        self.assertEqual(type(SeepageTopology()).__name__, 'SeepageTopology')


class TestPersistence(unittest.TestCase):
    def test_save_and_load(self):
        t = chain_topology(4)
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, 'topo.bin')
            t.save(path)
            u = SeepageTopology()
            u.load(path)
            self.assertEqual((u.node_number, u.link_number), (4, 3))
            for a, b in zip(t.get_links(), u.get_links()):
                np.testing.assert_array_equal(a, b)


if __name__ == '__main__':
    unittest.main()
