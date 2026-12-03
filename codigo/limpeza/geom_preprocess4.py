cmd_geom=r"""
def create_named_selection(primary, secondary, name):
    # V252: SpaceClaim 2025 R2 rejects empty selections and undoes the previous change.
    if primary.Items.Count == 0:
        print('Named selection {} not created (empty selection)'.format(name))
        return False
    NamedSelection.Create(primary, secondary)
    NamedSelection.Rename("Group1", name)
    return True
colors = {
    'cavidade': {'gravacao':(0,255,0), 'ajustamento':(255,255,0)},
    'macho': {'gravacao':(0,153,255), 'ajustamento':(211,189,171)},
    'post_mov_lev': {'gravacao':[(230,123,18), (255,153,0), (255,204,153), (78,97,0), (118,159,42), (204,255,153)], 'ajustamento':[(102,51,204), (102,102,204), (151,149,197), (255,102,102), (255,139,139), (204,153,153)]},
    'pl_ajust_faces': (15,36,62),
    'pl_ajust_ajust': (255,0,255),
    'folga_junta': (0,255,255),
    'cx_prec': (255,0,255),
    'furo_rosc_fin': (153,153,0),
    'furo_rosc_norm': (0,153,0),
    'furo_mand': (153,0,0),
    'alter_gravjunt': (255,0,0),
    'furo_pass_cx_f': (0,0,255),
    'aloj_paraf': (0,0,153),
    'bspt': (255,255,255),
    'npt': (183,207,195),
    'bspp': (232,236,216),
    'oleo': [(0,153,153), (102,102,102)],
    'aguas': [(114,255,205), (249,215,231), (148,87,34), (153,255,102), (204,153,255), (215,129,103), (255,102,153), (255,102,0), (153,204,204)],
    'unf': (255,169,255),
    'unc': (0,88,40)
}


#This module stores information regarding name parametrization of the mold CAD components, according to the company documentation  


#PODES DEFINIR ISTO NUM FICHEIRO JSON EXTERNO CONFIGURAVEL

estrutura = {
    'pl_enc_inj': 1,
    'pl_enc_inj_forn': '1-EF',
    'port_cavidades': 2,
    'port_machos': 3,
    'pl_interm_struc': 4,
    'calco': [5, 10],
    'pl_extrac': [11, 13],
    'pl_extrac_sup_ext': [14, 16],
    'pl_enc_ext': 17,
    'pl_enc_ext_forn': '17-EF',
    'pl_inj': 18,
    'pl_inj_forn': '18-EF',
    'apoio': [19, 22],
    'guia_princ': [23, 25],
    'guia_princ_casq': [26, 28],
    #'guia_prism': [29, 32],#guias perismaticas nao sao necessarias
    #'guia_prism_corr': [33, 36],
    'anilha_centr': [37, 40],
    'pes_molde': [41, 44],
    'trav_cav': [45, 46],
    'trav_macho': [47, 48],
    'pl_ajust_molde': [49, 62],
    #'casquilho': [63, 69],
    'pl_isol': [70, 84],
    'pl_pressao': [85, 89],
    'rolamento': 90,
    'rolamento_sup': [91, 94],
    'acess_apert_rapid': [95, 96],
    'pes_fecho': [97, 98]
}

cavidade = {
    'cavidade': [100, 120],
    'cavid_pl_div': [121, 140],
    'cavid_pl_ajust': [141, 147],
    'cavid_pl_ajust_post': [148, 154],
}

macho = {
    'macho': [200, 217],
    'macho_post_atrib': ['A', 'B'],
    'chapeu': [218, 220],
    'macho_pl_div': [221, 239],
    'macho_pl_ajust': [240, 254],
    'macho_pl_ajust_post': [255, 269],
    'chapeu_pl_ajust': [270, 284]
}

mov_mec = {
    'mov_mec': [300, 339],
    'mov_mec_post_atrib':['A', 'B'],
    'guia_inc': [340, 359],
    'mov_mec_cunha': [360, 364],
    'mov_mec_pl_ajust': [365, 384],
    'mov_mec_pl_desl': [385, 404],
    'mov_mec_corr': [405, 424],
    'guia_inc_casq': [425, 439],
    'guia_inc_pl': [440, 454],
    'mov_mec_bat': [455, 459],
    'mov_mec_ret': [460, 469],
    'mov_mec_ret_p': [470, 479],
    'mov_mec_pl': [480, 489],
    'mov_mec_casq': [490, 494],
    'ava_ext_pern_seg': [495, 498]
}

mov_ext = {
    'mov_ext': [500, 539],
    'mov_ext_post_atrib': ['A', 'B'],
    'levantador': [540, 569],
    'levantador_post_atrib': ['A', 'B'],
    'pl_des_mov_ext': [570, 579],
    'corr_mov_ext': [580, 594],
    'carrinho': [595, 614],
    'mov_ext_v': [615, 639],
    'mov_ext_v_ref': [640, 649],
    'levantador_v': [650, 664],
    'mov_ext_casq': [665, 669],
    'levantador_casq': [670, 674],
    'lev_mov_ext_pl': [675, 684],
    'lev_mov_ext_chav': [685, 694],
    'lev_mov_ext_casq_esp': [695, 697],
    'copo_refr': 698,
    'lev_mov_refr_prn_sex': [3000, 3009],
    'lev_mov_ext_pl_ajust': [3010, 3029],
    'mov_ext_v_ref_pl': [3030, 3049],
    'lev_mov_ext_v_aprt': [3050, 3059],
    'mov_ext_dr_acc': [3060, 3089],
    'lev_mov_ext_lmit_c': [3090, 3095],
    'lev_mov_ext_lmit_c_adpt': [3096, 3099]
}

mov_hid = {
    'mov_hid': [700, 724],
    'mov_hid_post_atrib': ['A', 'B'],
    'mov_hid_corr': [725, 734],
    'mov_hid_pl_desl': [735, 744],
    'mov_hid_pl_ajust': [745, 754],
    'mov_hid_cunha': [755, 759],
    'mov_hid_casq': [760, 764],
    'mov_hid_ext': [765, 774],
    'mov_hid_cil': [775, 784],
    'mov_hid_pl': [785, 790],
    'mov_hid_bat': [791, 794],
    'av_ext_seg_p': [795, 796],
    'mov_hid_guia': [797, 798]
}


mov_pneum = {
    'mov_pneum': [800, 824],
    'mov_pneum_post_atrib': ['A', 'B'],
    'mov_pneum_cil': [825, 834],
    'mov_pneum_corr': [835, 844],
    'mov_pneum_pl_desl': [845, 854],
    'mov_pneum_pl_ajust': [855, 864],
    'mov_pneum_cunha': [865, 869],
    'mov_pneum_casq': [870, 874],
    'mov_pneum_cil_ext': [875, 884],
    'mov_pneum_pl': [885, 890],
    'mov_pneum_sis_seg_abert': [891, 894],
    'mov_pneum_ret': [895, 896],
    'mov_pneum_bat': 897,
    'mov_pneum_guia': 898
}

injection = {
    'pl_isol_carb': [961, 969],
    'pl_carb': [975, 984],
    'inj_sys_sup': [3170, 3199]
}

accessories = {
    'date_marker': [1351, 1355],
    'rec_marker': [1356, 1359],
    'plast_marker': [1360, 1362] 
}


#This dict contains only names found in "preliminar" molds, which CAD isn't completed
#As such, the correct number tags aren't still assigned
#Entries are not ordered by type of function, as above
#Entries translation into functional objects may not be correct
#Use with care
preliminar = {
    'mov_ext': 'Ejection_Slides',
    'mov_mec': 'Mechanical_Slides',
    'pl_pressao': ['Pressure_Plate','Plates_Pressure'],
    'pl_ajust_molde': 'Fitting_Plate'
}

component_list = {'structure': estrutura, 'cavity': cavidade, 'core':macho, 'mechanical_mov': mov_mec, 'extraction_mov': mov_ext, 'hydraulic_mov': mov_hid, 'pneum_mov': mov_pneum, 'injection': injection, 'accessories':accessories, 'preliminar': preliminar}






class ComponentSelector:
    def __init__(self):
        self.component_list = component_list
        #keys to delete in final mold analysis
        self.final_analysis_out = {
            #'structure': ['pes_molde', 'casquilho', 'pes_fecho', 'rolamento_sup', 'rolamento', 'pl_isol', 'anilha_centr', 'pl_extrac', 'pl_extrac_sup_ext', 'guia_princ'],
            'structure': ["pl_extrac", "pl_extrac_sup_ext","guia_princ", "guia_princ_casq", "anilha_centr", "pes_molde", "casquilho", "rolamento", "rolamento_sup", "acess_apert_rapid"],
            #'mechanical_mov':['guia_inc','mov_mec_bat'],
            'mechanical_mov': ["guia_inc", "guia_inc_casq", "guia_inc_casq", "mov_mec_bat", "mov_mec_ret", "mov_mec_ret_p", "mov_mec_casq", "ava_ext_pern_seg"],
            #'extraction_mov': ['carrinho', 'mov_ext_casq', 'levantador_v', 'levantador_casq', 'lev_mov_ext_casq_esp', 'mov_ext_v', 'pl_des_mov_ext'],#'levantador','mov_ext'
            'extraction_mov': ["corr_mov_ext", "carrinho", "mov_ext_v", "mov_ext_v_ref", "levantador_v", "mov_ext_casq", "levantador_casq", "lev_mov_ext_chav", "lev_mov_ext_casq_esp", "copo_refr", "lev_mov_refr_prn_sex", "lev_mov_ext_v_aprt", "mov_ext_dr_acc", "lev_mov_ext_lmit_c", "lev_mov_ext_lmit_c_adpt"], 
            #'hydraulic_mov': ['av_ext_seg_p', 'mov_hid_cil', 'mov_hid_ext'],
            'hydraulic_mov': ["mov_hid_corr", "mov_hid_casq", "mov_hid_ext", "mov_hid_cil", "mov_hid_bat", "av_ext_seg_p", "mov_hid_guia"],
            #'pneum_mov': ['mov_pneum_cil', 'mov_pneum_cil_ext', 'mov_pneum_sis_seg_abert']
            'pneum_mov': ["mov_pneum_cil", "mov_pneum_corr", "mov_pneum_casq", "mov_pneum_cil_ext", "mov_pneum_sis_seg_abert", "mov_pneum_ret", "mov_pneum_bat", "mov_pneum_guia"],
            }
    


    #Returns a list of components suitable for the final mold analysis

    def get_final_list(self):
        output_dict = self.component_list.copy()
        #deletes preliminary component name key
        del output_dict['preliminar']
        #deletes components that aren't needed
        for k in output_dict.keys():
            for cname in output_dict[k].keys():
                if k in self.final_analysis_out.keys():
                    if cname in self.final_analysis_out[k]:
                        del output_dict[k][cname]
        return output_dict
    

    #Returns a list of components suitable for the preliminary mold analysis
    def get_preliminary_list(self):
        output_dict = self.component_list.copy()
        #deletes components that aren't needed
        for k in output_dict.keys():
            for cname in output_dict[k].keys():
                if k in self.final_analysis_out.keys():
                    if cname in self.final_analysis_out[k]:
                        del output_dict[k][cname]
        return output_dict


import re
#custom modules



        


class ComponentRemoval:
    def __init__(self, final=False, moldname='UL794', zone='all', sym=False, plate=False):
        
        #Prepares the geometry to the required finite element analysis
        #final: True if mould geometry is the final one. If preliminary - False
        #moldname: name of the mould project
        
        self.final = final
        self.moldname = moldname
        self.zone = zone
        self.sym = sym
        self.plate = plate
        self.component_list = None
        self.bodies = None
        self.active_bodies = None
        self.get_components()


    def get_components(self):
        c = ComponentSelector()
        if self.final:
            self.component_list = c.get_final_list()
        else:
            self.component_list = c.get_preliminary_list()


    def get_part_id(self, bodyname):
        segname = bodyname.strip().split('_')
        if self.moldname in segname[0]:
            try:
                _id = self.extract_id(segname[1])
            except:
                return False
            if self.check_if_valid_id(segname[1]):
                if isinstance(_id, list):
                    if not _id:#if list is empty
                        return False
                    else:
                        _id = _id[0]
                        return _id
                elif isinstance(_id, int):
                    return _id
                else:
                    return False
            else:
                return False
        else:
            return False


    def extract_id(self, bodyname):
        return list(map(int, re.findall(r'\d+', bodyname)))


    #checks if there is a letter left to the ID - can be a screw (M46) by which the id is not valid
    def check_if_valid_id(self, bodyname):
        try:
            int(bodyname[0])
            return True
        except:
            return False


    def find(self, bodyname):
        _id = self.get_part_id(bodyname)
        if _id != False:
            #print('ID: {}'.format(_id))
            for struc in self.component_list.keys():
                for component, num in self.component_list[struc].items():
                    if isinstance(num, list):
                        if _id >= num[0] and _id <= num[1]:
                            #print('Matching id found: {}'.format(component))
                            return component
                    else:
                        if _id == num:
                            #print('Matching id found: {}'.format(component))
                            return component
        else:
            #checks for bodies that are named using the preliminary mould naming convention 
            if self.final == False:
                for k in self.component_list['preliminar'].keys():
                    if isinstance(self.component_list['preliminar'][k], list):
                        for cname in self.component_list['preliminar'][k]:
                            if cname in bodyname:
                                return k
                    else:
                        if self.component_list['preliminar'][k] in bodyname:
                            return k
            else:
                return False
        return False


    def suppress(self, body):
        #Supresses bodies for physics
        selec = Selection.Create(body)
        suppress = True
        ViewHelper.SetSuppressForPhysics(selec, suppress)


    def change_vis(self, body):
        #Changes visibility of the body
        selection = Selection.Create(body)
        visibility = VisibilityType.Hide
        inSelectedView = False
        faceLevel = False
        ViewHelper.SetObjectVisibility(selection, visibility, inSelectedView, faceLevel)
    

    def remove_from_active(self, bodies):
        #removes bodies from list of active bodies
        for body in bodies:
            self.active_bodies.Remove(body)
    

    def get_active_bodies(self):
        return self.active_bodies


    #detects if body belongs to the core or cavity sides
    def in_zone(self, body):
        max_count = 100#safety measure - number of maximum "up levels" on spaceclaim tree
        counter = 0
        
        #if all zones are wanted, there is no need to filter
        if self.zone == 'all':
            return True

        obj = body
        while True:
            try:
                side_str = False
                zone_str = False

                name = obj.Parent.GetName()
                name_sections = name.strip().split('_')
                if self.moldname in name_sections[0]:
                        #if self.zone in name_sections[1].lower():
                        #    if 'side' in name_sections[1].lower() or 'side' in name_sections[2].lower():
                        #         return True
                        for sec in name_sections:
                            if self.zone in sec.lower():
                                zone_str = True
                            elif 'side' in sec.lower():
                                side_str = True
                if side_str and zone_str:
                    return True
                    
                counter += 1
                obj = obj.Parent
                if counter == max_count:
                    return False
            except:
                #part does not have any reference to the mold side which belongs
                return False


    def handle_plates(self):
        print('Handling contact plates')
        if self.sym:
            #for body in self.active_bodies:
            for body in GetRootPart().GetAllBodies():
                if body.IsSuppressed == False:
                    bodyname = body.Parent.GetName()
                    comp_list_key = self.find(bodyname)
                    if comp_list_key == 'pl_pressao' or comp_list_key == 'pl_ajust_molde':
                        s = Selection.Create([body])
                        #result = Copy.ToClipboard(s)
                        #result = Paste.FromClipboard()
                        result = Copy.Execute(s)
                        self.suppress([body])
                        self.change_vis([body])
                        self.remove_from_active([body])
                        #result = Delete.Execute(s)


    def part_cleanup(self):
        print('Supressing unnecessary bodies...')
        self.bodies = GetRootPart().GetAllBodies()
        self.active_bodies = GetRootPart().GetAllBodies()
        to_supress = []
        removed = 0
        total_bodies = len(self.bodies)
        for i, body in enumerate(self.bodies):
            if i % 200 == 0:#at each 200 bodies, delete list - better spaceclaim performance?
                if len(to_supress) > 1:
                    removed += len(to_supress)
                    self.suppress(to_supress)
                    self.change_vis(to_supress)
                    self.remove_from_active(to_supress)
                    del to_supress#is this faster??
                    to_supress = []
                    print('Supressed {} bodies'.format(removed))
                    print('Analysed {} bodies of {}'.format(i+1, total_bodies))

            #bodyname = body.GetName()
            bodyname = body.Parent.GetName()
            to_keep = self.find(bodyname)
            in_zone = self.in_zone(body)
            if to_keep == False or in_zone == False:
                #print('Supressing: {}'.format(bodyname))
                to_supress.append(body)
            #print('PROGRESS: {} of {}'.format(i, len(self.bodies)))

        self.suppress(to_supress)
        self.change_vis(to_supress)
        removed += len(to_supress)
        print('Supressed {} bodies'.format(removed))
        print('Analysed {} bodies of {}'.format(i+1, total_bodies))
    

    def draw_inj_plate(self, tol=1e-4):
        #draws the injection machine plate on the CAD assembly
        for body in self.active_bodies:
            bodyname = body.Parent.GetName()
            _id = self.get_part_id(bodyname)
            if _id == 17:
                plate17 = body
                break
        min_corner = plate17.Shape.GetBoundingBox(Matrix()).MinCorner
        max_corner = plate17.Shape.GetBoundingBox(Matrix()).MaxCorner
        curves = List[ITrimmedCurve]()
        curveSegment = CurveSegment.Create(Point.Create(min_corner[0],min_corner[1],min_corner[2]), Point.Create(min_corner[0],max_corner[1],min_corner[2]))
        curves.Add(curveSegment)
        curveSegment = CurveSegment.Create(Point.Create(min_corner[0],max_corner[1],min_corner[2]), Point.Create(max_corner[0],max_corner[1],min_corner[2]))
        curves.Add(curveSegment)
        curveSegment = CurveSegment.Create(Point.Create(max_corner[0],max_corner[1],min_corner[2]), Point.Create(max_corner[0],min_corner[1],min_corner[2]))
        curves.Add(curveSegment)
        curveSegment = CurveSegment.Create(Point.Create(max_corner[0],min_corner[1],min_corner[2]), Point.Create(min_corner[0],min_corner[1],min_corner[2]))
        curves.Add(curveSegment)
        print('Creating planar body')
        frame = Frame.Create(Point.Create(min_corner[0]/2,min_corner[1]/2,min_corner[2]), Direction.DirZ)
        plane = Plane.Create(frame)
        designResult = PlanarBody.Create(plane, curves)
        designBody = designResult.CreatedBody
        print('Creating selection')
        selection = Selection.Create(designBody.Faces[0])
        options = ExtrudeFaceOptions()
        options.ExtrudeType = ExtrudeType.Add
        result = ExtrudeFaces.Execute(selection, MM(-200), options)



        for i, body in enumerate(GetRootPart().GetAllBodies()):
            if body.IsSuppressed == False:
                max_corner = body.Shape.GetBoundingBox(Matrix()).MaxCorner
                if max_corner[2] <= min_corner[2] + tol:
                    body.SetName('Inj_Plate')
        print('Finished!')


    def run(self):
        self.part_cleanup()
        self.handle_plates()
        if self.plate:
            if self.zone == 'all' or self.zone == 'core':
                self.draw_inj_plate()
        #self.handle_plates()




#Class edits the mould geometry to implement symmetry boundary conditions

class Symmetry:
    def __init__(self, sym_plane='x'):
        self.sym_plane = sym_plane
        self.tolerance = 0.02
    

    def create(self):
        print('Editing geometry for symmetry')
        #gets the ansys spaceclaim symmetry plane object
        if self.sym_plane == 'x':
            plane = Plane.PlaneYZ
        elif self.sym_plane == 'y':
            plane = Plane.PlaneZX
        elif self.sym_plane  == 'z':
            plane = Plane.PlaneXY
        #cuts all objects of the model
        bodies = GetRootPart().GetAllBodies()
        selection = BodySelection.Create(bodies)
        result = SplitBody.ByCutter(selection, plane)
        #deletes bodies that are on the wrong side of the symmetry plane
        to_delete = []
        for body in GetRootPart().GetAllBodies():
            min_corner = body.Shape.GetBoundingBox(Matrix()).MinCorner
            #max_corner = body.Shape.GetBoundingBox(Matrix()).MaxCorner
            if self.sym_plane == 'x':
                if min_corner[0] >= 0 - self.tolerance:
                    to_delete.append(body)
            elif self.sym_plane == 'y':
                if min_corner[1] >= 0 - self.tolerance:
                    to_delete.append(body)
            elif self.sym_plane == 'z':
                if min_corner[2] >= 0 - self.tolerance:
                    to_delete.append(body)
        selection = BodySelection.Create(to_delete)
        result = Combine.RemoveRegions(selection)

        #deletes bodies that are on the wrong side of the symmetry plane - second pass
        to_delete = []
        for body in GetRootPart().GetAllBodies():
            center = body.Shape.GetBoundingBox(Matrix()).Center
            #max_corner = body.Shape.GetBoundingBox(Matrix()).MaxCorner
            if self.sym_plane == 'x':
                if center[0] >= 0 - self.tolerance:
                    to_delete.append(body)
            elif self.sym_plane == 'y':
                if center[1] >= 0 - self.tolerance:
                    to_delete.append(body)
            elif self.sym_plane == 'z':
                if center[2] >= 0  - self.tolerance:
                    to_delete.append(body)
        selection = BodySelection.Create(to_delete)
        result = Combine.RemoveRegions(selection)
        print('Symmetry operation concluded')
    

    def create_brute_force(self):
        min_point = [0,0,0]
        max_point = [0,0,0]
        print('Cut extruding half assembly for symmetry')
        bodies = GetRootPart().GetAllBodies()
        for i, body in enumerate(bodies):
            min_corner = body.Shape.GetBoundingBox(Matrix()).MinCorner
            max_corner = body.Shape.GetBoundingBox(Matrix()).MaxCorner
            for c in range(len(min_point)):
                if min_corner[c] < min_point[c]:
                    min_point[c] = float(min_corner[c])
                if max_corner[c] > max_point[c]:
                    max_point[c] = float(max_corner[c])
        
        curves = List[ITrimmedCurve]()
        if self.sym_plane == 'x':
            curveSegment = CurveSegment.Create(Point.Create(0,min_point[1],min_point[2]), Point.Create(0,min_point[1],max_point[2]))
            curves.Add(curveSegment)
            curveSegment = CurveSegment.Create(Point.Create(0,min_point[1],max_point[2]), Point.Create(0,max_point[1],max_point[2]))
            curves.Add(curveSegment)
            curveSegment = CurveSegment.Create(Point.Create(0,max_point[1],max_point[2]), Point.Create(0,max_point[1],min_point[2]))
            curves.Add(curveSegment)
            curveSegment = CurveSegment.Create(Point.Create(0,max_point[1],min_point[2]), Point.Create(0,min_point[1],min_point[2]))
            curves.Add(curveSegment)
            print('Creating planar body')
            frame = Frame.Create(Point.Create(0,0,0), Direction.DirX)
            plane = Plane.Create(frame)
            designResult = PlanarBody.Create(plane, curves)
            designBody = designResult.CreatedBody
            cut_dist = max_point[0] +10

        elif self.sym_plane == 'y':
            curveSegment = CurveSegment.Create(Point.Create(min_point[1],0,min_point[2]), Point.Create(min_point[1],0,max_point[2]))
            curves.Add(curveSegment)
            curveSegment = CurveSegment.Create(Point.Create(min_point[1],0,max_point[2]), Point.Create(max_point[1],0,max_point[2]))
            curves.Add(curveSegment)
            curveSegment = CurveSegment.Create(Point.Create(max_point[1],0,max_point[2]), Point.Create(max_point[1],0,min_point[2]))
            curves.Add(curveSegment)
            curveSegment = CurveSegment.Create(Point.Create(max_point[1],0,min_point[2]), Point.Create(min_point[1],0,min_point[2]))
            curves.Add(curveSegment)
            print('Creating planar body')
            frame = Frame.Create(Point.Create(0,0,0), Direction.DirY)
            plane = Plane.Create(frame)
            designResult = PlanarBody.Create(plane, curves)
            designBody = designResult.CreatedBody
            cut_dist = max_point[1] +10
        
        elif self.sym_plane == 'z':
            curveSegment = CurveSegment.Create(Point.Create(min_point[1],min_point[2],0), Point.Create(min_point[1],max_point[2],0))
            curves.Add(curveSegment)
            curveSegment = CurveSegment.Create(Point.Create(min_point[1],max_point[2],0), Point.Create(max_point[1],max_point[2],0))
            curves.Add(curveSegment)
            curveSegment = CurveSegment.Create(Point.Create(max_point[1],max_point[2],0), Point.Create(max_point[1],min_point[2],0))
            curves.Add(curveSegment)
            curveSegment = CurveSegment.Create(Point.Create(max_point[1],min_point[2],0), Point.Create(min_point[1],min_point[2],0))
            curves.Add(curveSegment)
            print('Creating planar body')
            frame = Frame.Create(Point.Create(0,0,0), Direction.DirZ)
            plane = Plane.Create(frame)
            designResult = PlanarBody.Create(plane, curves)
            designBody = designResult.CreatedBody
            cut_dist = max_point[2] +10
        

        print('Creating selection')
        selection = Selection.Create(designBody.Faces[0])
        print('Cutting assembly {}mm to create symmetry'.format(cut_dist))
        #selection = Selection.Create( result)
        options = ExtrudeFaceOptions()
        options.ExtrudeType = ExtrudeType.Cut
        result = ExtrudeFaces.Execute(selection, cut_dist, options)












class NamedSelections:
    def __init__(self, moldname='UL794', symmetry=False, sym_axis='x', zone='all', plate=False):
        
        #Class creates named selections to impose the boundary conditions in the numerical model
        #active_bodies: list of bodies considered to the numerical simulation - provides a faster search
        
        self.colors = colors
        self.sc_colors = colors.copy()
        #self.active_bodies = active_bodies
        self.moldname = moldname
        self.symmetry = symmetry
        self.sym_axis = sym_axis
        self.zone = zone
        self.plate = plate
        #self.translate_colors()
    

    def translate_colors(self):
        for part in self.colors.keys():
            if isinstance(self.colors[part], dict):
                for loc in self.colors[part]:
                    if isinstance(self.colors[part][loc], list):
                        for i, color in enumerate(self.colors[part][loc]):
                            sc_color = Color.FromArgb(color[0], color[1], color[2])
                            self.sc_colors[part][loc][i] = sc_color
                    else:
                        color = self.colors[part][loc]
                        sc_color = Color.FromArgb(color[0], color[1], color[2])
                        self.sc_colors[part][loc] = sc_color
            elif isinstance(self.colors[part], list):
                for i, color in enumerate(self.colors[part]):
                    sc_color = Color.FromArgb(color[0], color[1], color[2])
                    self.sc_colors[part][i] = sc_color
            else:
                color = self.colors[part]
                sc_color = Color.FromArgb(color[0], color[1], color[2])
                self.sc_colors[part] = sc_color


    def pressure_bc(self):
        #Creates the boundary conditions related to pressure. Uses face color as feature extraction
        #gets colors used for these boundary conditions
        #cavity_color = self.sc_colors['cavidade']['gravacao']
        #core_color = self.sc_colors['macho']['gravacao']
        #insert_color = self.sc_colors['post_mov_lev']['gravacao']
        cavity_color = self.colors['cavidade']['gravacao']
        cavity_color_a = self.colors['cavidade']['ajustamento']
        core_color = self.colors['macho']['gravacao']
        core_color_a = self.colors['macho']['ajustamento']
        insert_color = self.colors['post_mov_lev']['gravacao']
        #prepares lists for named selection creation
        cavity_p = []
        cavity_a = []
        core_p = []
        core_a = []
        insert_p = []
        #iterates over faces of active bodies
        #for b, body in enumerate(self.active_bodies):
        for b, body in enumerate(GetRootPart().GetAllBodies()):
            if body.IsSuppressed == False:
                for f, face in enumerate(body.Faces):
                    #gets the color of the face
                    sel = Selection.Create(face)
                    face_color_sc = ColorHelper.GetColor(sel)
                    face_color = (face_color_sc.R, face_color_sc.G, face_color_sc.B)
                    #if color matches cavity
                    if face_color == cavity_color:
                    #if face_color.Equals(cavity_color):
                    #if face_color.R == cavity_color[0] and face_color.G == cavity_color[1] and face_color.B == cavity_color[2]:
                        cavity_p.append(face)
                    elif face_color == core_color:
                    #elif face_color.R == core_color[0] and face_color.G == core_color[1] and face_color.B == core_color[2]:
                        core_p.append(face)
                    elif face_color in insert_color:
                    #elif face_color.R == insert_color[0] and face_color.G == insert_color[1] and face_color.B == insert_color[2]:
                        insert_p.append(face)
                    elif face_color == cavity_color_a:
                        cavity_a.append(face)
                    elif face_color == core_color_a:
                        core_a.append(face)

        #creates spaceclaim selection objects
        cav_sel = Selection.Create(cavity_p)
        core_sel = Selection.Create(core_p)
        ins_sel = Selection.Create(insert_p)
        cav_a_sel = Selection.Create(cavity_a)
        core_a_sel = Selection.Create(core_a)
        #################################### NAMED SELECTIONS NAMES MUST COME FROM A JSON FILE ############################
        #dummy secondary selection - needed
        secondarySelection = Selection.Empty()
        #cavity pressure named selection
        create_named_selection(cav_sel, secondarySelection, "Cavity_Pressure")  # V252
        #core pressure named selection
        create_named_selection(core_sel, secondarySelection, "Core_Pressure")  # V252
        #insert pressure named selection
        create_named_selection(ins_sel, secondarySelection, "Insert_Pressure")  # V252
        #cavity adjustment named selection
        create_named_selection(cav_a_sel, secondarySelection, "Cavity_Adj")  # V252
        #core adjustment named selection
        create_named_selection(core_a_sel, secondarySelection, "Core_Adj")  # V252
        print('Assigned pressure related named selections')


    def get_part_id(self, bodyname):
        segname = bodyname.strip().split('_')
        if self.moldname in segname[0]:
            try:
                _id = self.extract_id(segname[1])
            except:
                return False
            if self.check_if_valid_id(segname[1]):
                if isinstance(_id, list):
                    if not _id:#if list is empty
                        return False
                    else:
                        _id = _id[0]
                        return _id
                elif isinstance(_id, int):
                    return _id
                else:
                    return False
            else:
                return False
        else:
            return False


    def extract_id(self, bodyname):
        return list(map(int, re.findall(r'\d+', bodyname)))


    def check_if_valid_id(self, bodyname):
        try:
            int(bodyname[0])
            return True
        except:
            return False


    def remote_force_bc(self):
        body17 = []
        #gets all bodies which have an ID of 17
        for i, body in enumerate(GetRootPart().GetAllBodies()):
            if body.IsSuppressed == False:
                name = body.Parent.GetName()
                _id = self.get_part_id(name)
                #searches for plate number 17
                if _id == 17:#Plate 17 is selected
                    body17.append(body)
                    #placa17 = body
                    #break
        
        #selects the body which has the face with the biggest area
        faces = {}
        for i, body in enumerate(body17):
            areas = []
            for face in body.Faces:
                areas.append(face.Area)
            faces[i] = max(areas)

        placa17 = body17[max(faces, key=faces.get)]
        #placa17 = body17[max(faces.keys())]

        #points = []
        #for i, face in enumerate(placa17.Faces):
        #    point = face.GetFacePoint(1,1)
        #    points.append(point[2])#z axis
            
        #minimum = min(points)

        faces = {}
        area = {}
        y_pos = {}
        for i, face in enumerate(placa17.Faces):
            #time.sleep(1)
            #point = face.GetFacePoint(1,1)
            #if point[2] == minimum:
            #selection = Selection.Create(face)
            #options = SetColorOptions()
            #options.FaceColorTarget = FaceColorTarget.Face
            #ColorHelper.SetColor(selection, options, Color.FromArgb(255, 128, 255, 128))
            #print(i)
            normal = face.GetFaceNormal(1,1)
            if round(normal[0],4) <= 0.0001 and round(normal[1],4) <= 0.0001 and round(abs(normal[2]),3) > 0.99:
                if face.Evaluate(1,1).MaxCurvature == 0.0:
                    #target_face = face
                    point = face.GetFacePoint(1,1)
                    #faces[point[2]] = face
                    y_pos[i] = point[2]
                    area[i] = face.Area

        ordered_areas = sorted(area.values())
        max1 = ordered_areas[-1]
        max2 = ordered_areas[-2]


        best_faces = []


        for key, value in area.items():
            if value == max1 or value == max2:
                best_faces.append(key)

        
        y = 0
        best = 0
        counter = 0
        for f in best_faces:
            if counter == 0:
                y = y_pos[f]
                best = f
                counter += 1
        else:
            if y_pos[f] < y:
                y = y_pos[f]
                best = f
                counter += 1
        


        target_face = placa17.Faces[best]
        #target_face = placa17.Faces[2]
        #curv =target_face.Evaluate(1,1).MaxCurvature
        #print(target_face.GetFaceNormal(1,1) )
        #print(curv)
        primarySelection = Selection.Create(target_face)
        secondarySelection = Selection.Empty()
        create_named_selection(primarySelection, secondarySelection, "Remote_Force")  # V252
        print('Assigned remote force related named selections')
    

    def fix_bc(self):
        body17 = []
        #gets all bodies which have an ID of 17
        #for i, body in enumerate(self.active_bodies):
        for i, body in enumerate(GetRootPart().GetAllBodies()):
            if body.IsSuppressed == False:
                name = body.Parent.GetName()
                _id = self.get_part_id(name)
                #searches for plate number 17
                if _id == 1:#Plate 1 is selected
                    body17.append(body)
                    #placa17 = body
                    #break
        
        #selects the body which has the face with the biggest area
        faces = {}
        for i, body in enumerate(body17):
            areas = []
            for face in body.Faces:
                areas.append(face.Area)
            faces[i] = max(areas)

        placa17 = body17[max(faces, key=faces.get)]

        #points = []
        #for i, face in enumerate(placa17.Faces):
        #    point = face.GetFacePoint(1,1)
        #    points.append(point[2])#z axis
            
        #minimum = min(points)

        faces = {}
        area = {}
        y_pos = {}
        for i, face in enumerate(placa17.Faces):
            #time.sleep(1)
            #point = face.GetFacePoint(1,1)
            #if point[2] == minimum:
            #selection = Selection.Create(face)
            #options = SetColorOptions()
            #options.FaceColorTarget = FaceColorTarget.Face
            #ColorHelper.SetColor(selection, options, Color.FromArgb(255, 128, 255, 128))
            #print(i)
            normal = face.GetFaceNormal(1,1)
            if round(normal[0],4) <= 0.0001 and round(normal[1],4) <= 0.0001 and round(abs(normal[2]),3) > 0.99:
                if face.Evaluate(1,1).MaxCurvature == 0.0:
                    #target_face = face
                    point = face.GetFacePoint(1,1)
                    #faces[point[2]] = face
                    y_pos[i] = point[2]
                    area[i] = face.Area

        ordered_areas = sorted(area.values())
        max1 = ordered_areas[-1]
        max2 = ordered_areas[-2]


        best_faces = []


        for key, value in area.items():
            if value == max1 or value == max2:
                best_faces.append(key)

        
        y = 0
        best = 0
        counter = 0
        for f in best_faces:
            if counter == 0:
                y = y_pos[f]
                best = f
                counter += 1
        else:
            if y_pos[f] > y:
                y = y_pos[f]
                best = f
                counter += 1


        target_face = placa17.Faces[best]
        #target_face = placa17.Faces[2]
        #curv =target_face.Evaluate(1,1).MaxCurvature
        #print(target_face.GetFaceNormal(1,1) )
        #print(curv)
        primarySelection = Selection.Create(target_face)
        secondarySelection = Selection.Empty()
        create_named_selection(primarySelection, secondarySelection, "Fix")  # V252
        print('Assigned fix related named selections')


    def sym_bc(self, tol=1e-4):
        sym_faces = []
        #for b, body in enumerate(self.active_bodies):
        for b, body in enumerate(GetRootPart().GetAllBodies()):
            if body.IsSuppressed == False and body.GetName() != 'Inj_Plate':
                for f, face in enumerate(body.Faces):
                    normal = face.GetFaceNormal(1,1)
                    point = face.GetFacePoint(1,1)
                    if self.sym_axis == 'x':
                        ref = 0
                    elif self.sym_axis == 'y':
                        ref = 1
                    elif self.sym_axis == 'z':
                        ref = 2
                    #filters face based on point on sym plane, normal vector and curvature 
                    if point[ref] >= 0 - tol and point[ref] <= 0 + tol:
                        if round(normal[ref], 3) > 0.99:
                            if face.Evaluate(1,1).MaxCurvature < 0.1:
                                sym_faces.append(face)
        primarySelection = Selection.Create(sym_faces)
        secondarySelection = Selection.Empty()
        create_named_selection(primarySelection, secondarySelection, "Symmetry")  # V252
        print('Assigned symmetry related named selections')
    

    def plate_BC(self):#, tol=1e-4):
        no_x = []
        no_y = []
        no_z = []
        for i, body in enumerate(GetRootPart().GetAllBodies()):
            if body.GetName() == 'Inj_Plate':
                for i, face in enumerate(body.Faces):
                    normal = face.GetFaceNormal(1,1)
                    if abs(normal[0]) > 0.99:
                        no_x.append(face)
                    elif abs(normal[1]) > 0.99:
                        no_y.append(face)
                    elif normal[2] < -0.99:
                        no_z.append(face)

        #
        primarySelection = Selection.Create(no_x)
        secondarySelection = Selection.Empty()
        create_named_selection(primarySelection, secondarySelection, "Plate_surf_x")  # V252
        #
        primarySelection2 = Selection.Create(no_y)
        secondarySelection2 = Selection.Empty()
        create_named_selection(primarySelection2, secondarySelection2, "Plate_surf_y")  # V252
        #
        primarySelection3 = Selection.Create(no_z)
        secondarySelection3 = Selection.Empty()
        create_named_selection(primarySelection3, secondarySelection3, "Remote_Force")  # V252
        



class GeomPreprocess:
    def __init__(self, moldpath, moldname, final, symmetry, zone, casepath, sym_axis='x', plate=False):
        self.moldpath = moldpath
        self.final = final
        self.moldname = moldname
        self.symmetry = symmetry
        self.zone = zone
        self.casepath = casepath
        self.sym_axis = sym_axis
        self.plate = plate
    
    def run(self, saveCAD=False):
        #try:
        DocumentOpen.Execute(self.moldpath)###
        g = ComponentRemoval(final=False, moldname='', zone=self.zone, sym=self.symmetry, plate=self.plate)#moldname=self.moldname
        g.run()
        #ab = g.get_active_bodies()
        if self.symmetry:
            s = Symmetry(sym_plane=self.sym_axis)
            s.create()
        n = NamedSelections(symmetry=self.symmetry, moldname='', zone=self.zone, sym_axis=self.sym_axis, plate=self.plate)#moldname=self.moldname
        n.pressure_bc()
        if not self.plate:
            if self.zone == 'all' or self.zone == 'core':
                n.remote_force_bc()
        if self.zone == 'all' or self.zone == 'cavity':
            n.fix_bc()
        if self.symmetry:
            n.sym_bc()
        if self.plate:
            if self.zone == 'all' or self.zone == 'core':
                n.plate_BC()
        
        if saveCAD:
            if self.zone == 'core':
                filepath = "/".join((self.casepath, self.moldname)) + "_core" + ".scdoc"
            elif self.zone == 'cavity':
                filepath = "/".join((self.casepath, self.moldname)) + "_cavity" + ".scdoc"
            else:
                filepath = "/".join((self.casepath, self.moldname)) + "_new" + ".scdoc"
            
            DocumentSave.Execute(filepath,)

        return True
        #except:
        #    return False
    

#gp = GeomPreprocess('A', 'UL794', False, sym, 'all')
#gp.run()

def run200(moldpath, moldname, final, casepath, sym):
    gp = GeomPreprocess(moldpath, moldname, final, sym, 'core', casepath, sym_axis=SYM_AXIS, plate=PLATE)
    gp.run(saveCAD=True)

def run100(moldpath, moldname, final, casepath, sym):
    gp = GeomPreprocess(moldpath, moldname, final, sym, 'cavity', casepath, sym_axis=SYM_AXIS, plate=PLATE)
    gp.run(saveCAD=True)

def runall(moldpath, moldname, final, casepath, sym):
    gp = GeomPreprocess(moldpath, moldname, final, sym, 'all', casepath, sym_axis=SYM_AXIS, plate=PLATE)
    gp.run(saveCAD=True)


CASEPATH = ""
MOLDPATH = "D:\\Simoldes\\UL794_Preliminar_Mold_3D.scdoc"
MOLDNAME = "UL794"
FINAL = False
SYMMETRY = True
SYM_AXIS = 'x'
PLATE = True

run100(MOLDPATH, MOLDNAME, FINAL, CASEPATH, SYMMETRY)"""

