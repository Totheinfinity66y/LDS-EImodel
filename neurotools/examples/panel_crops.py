"""Independent source crops. Do not distribute the reference copies."""
from pathlib import Path
import json,sys,hashlib
import pymupdf as f
from PIL import Image
urls=["https://web.stanford.edu/class/cs379c/archive/2016/calendar_invited_talks/articles/SussilloandBarakNC-13.pdf","https://pnicompneurojc.github.io/papers/Beiran%202021.pdf","https://pnicompneurojc.github.io/papers/Mastrogiuseppe%202018.pdf","https://www.cns.nyu.edu/wanglab/publications/pdf/xie.science2022.pdf","https://journals.plos.org/ploscompbiol/article/file?id=10.1371%2Fjournal.pcbi.1007655&type=printable","https://pmc.ncbi.nlm.nih.gov/articles/PMC9284159/"]
pdfs=[
('01_Xie','Xie',3,(142,323),3,dict(Fig2A_rank1=(8,13,201,224),Fig2A_rank2=(206,13,393,224),Fig2A_rank3=(397,13,582,224),Fig2B_angle=(587,14,836,224),Fig2C_VAF=(5,227,477,421),Fig2D_index=(482,228,659,420),Fig2D_item=(659,228,839,420),Fig2E_summary=(5,422,839,702))),
('02_Beiran','Beiran',14,(54,67),1,{}),
('03_Sussillo','Sussillo',9,(54,68),0,dict(F3_left=(14,9,430,250),F3_right=(441,9,641,251))),
('04_Mastro','Mastro',4,(57,91),2,dict(F1A_schematic=(19,17,590,174),F1B_regimes=(21,191,310,500),F1B_stationary=(316,219,512,344),F1B_zero=(316,344,512,504),F1B_structured_chaos=(516,219,684,344),F1B_homogeneous_chaos=(516,344,684,504),F1CD_key=(815,20,950,66),F1C=(692,67,955,260),F1D=(699,272,956,501))),
('04_Mastro','Mastro',6,(60,91),2,dict(F2A_schematic=(56,19,252,191),F2B_activation=(259,19,492,258),F2B_projection=(500,64,665,230),F2C_alignment=(674,19,902,85),F2C_std=(685,86,885,257),F2D_orthogonal=(56,270,315,530),F2D_input_n=(348,270,590,530),F2D_bistable=(622,270,875,530))),
('05_Bondanelli','Bondanelli',4,(190,70),4,dict(g05_1A=(18,12,332,235),g09_1A=(339,12,630,235),g05_1B=(18,257,332,497),g09_1B=(339,257,630,497),g05_1C=(18,505,332,717),g09_1C=(339,505,630,717))),
('05_Bondanelli','Bondanelli',6,(135,72),4,dict(Fig2A_upper=(14,9,246,178),Fig2A_lower=(14,178,246,290),Fig2B=(285,9,561,286),Fig2C=(590,9,892,286)))]
for i,(top,end,div) in enumerate([(9,157,86),(159,301,230),(302,451,371)]):
 a,b,c,d='ABCD EFGH IJKL'.split()[i]
 for key,x,y in [(a,10,170),(c,320,489),(d,490,644)]:pdfs[1][-1]['Fig3'+key]=[x,top,y,end]
 pdfs[1][-1]['Fig3'+b+'_matrix']=[175,top,319,div]
 pdfs[1][-1]['Fig3'+b+'_modes']=[190,div,293,end]
dub={"Fig3a_input":[8,194,182,408],"Fig3a_network":[184,226,610,449],"Fig3a_output":[612,195,788,413],"Fig3b_m_n":[888,45,1113,243],"Fig3b_I_n":[1191,45,1407,243],"Fig3c_latent":[900,272,1424,594],"Fig3d_circuit":[1568,71,2035,242],"Fig3e_choices":[1549,305,2100,635],"Fig3f_input":[3,808,166,1039],"Fig3f_network":[168,844,607,1079],"Fig3f_output":[611,810,776,1040],"Fig3g_mode1":[886,628,1154,860],"Fig3g_mode2":[1166,628,1437,860],"Fig3h_stim1_kappa1":[839,886,1085,1098],"Fig3h_stim1_kappa2":[869,1103,1086,1314],"Fig3h_stim2_kappa1":[1096,886,1303,1098],"Fig3h_stim2_kappa2":[1096,1103,1303,1282],"Fig3h_frequency":[1315,945,1479,1166],"Fig3i_circuit":[1515,641,2100,991],"Fig3j_trained":[1576,1061,1734,1250],"Fig3j_reduced":[1742,1061,1886,1250],"Fig3j_scale":[1896,1058,2054,1253],"Fig4a_network":[118,75,569,348],"Fig4a_connectivity_space":[839,0,1279,465],"Fig4a_n_I":[839,70,956,214],"Fig4a_m_I":[963,70,1084,214],"Fig4a_w_I":[1092,70,1277,214],"Fig4a_m_n":[963,217,1084,339],"Fig4a_w_n":[1092,217,1277,339],"Fig4a_w_m":[1092,342,1277,463],"Fig4a_population1":[1421,27,1693,362],"Fig4a_population2":[1743,27,2006,362],"Fig4a_covariance_scale":[2010,130,2100,360],"Fig4b_ctx_A":[88,585,391,665],"Fig4b_ctx_B":[436,584,741,665],"Fig4b_input_A":[0,704,302,842],"Fig4b_input_B":[0,872,302,1041],"Fig4b_network":[307,667,669,1041],"Fig4b_output":[670,758,878,1074],"Fig4c_ctxA_trained_marginal":[992,565,1186,695],"Fig4c_ctxA_trained_matrix":[1009,696,1186,856],"Fig4c_ctxA_pop1_marginal":[1206,565,1327,695],"Fig4c_ctxA_pop1_matrix":[1206,696,1327,856],"Fig4c_ctxA_pop2_marginal":[1344,571,1454,695],"Fig4c_ctxA_pop2_matrix":[1344,696,1457,856],"Fig4c_ctxB_trained_marginal":[998,879,1186,999],"Fig4c_ctxB_trained_matrix":[1009,1000,1186,1152],"Fig4c_ctxB_pop1_marginal":[1206,879,1327,999],"Fig4c_ctxB_pop1_matrix":[1206,1000,1327,1152],"Fig4c_ctxB_pop2_marginal":[1344,885,1454,999],"Fig4c_ctxB_pop2_matrix":[1344,1000,1457,1151],"Fig4c_scale":[1486,691,1592,943],"Fig4c_headers":[1074,513,1447,556],"Fig4d_accuracy":[1596,610,2039,1016]}
def main(src,dst):
 dst.mkdir(parents=True,exist_ok=True);details={}
 for group,docname,page,(x,y),url,boxes in pdfs:
  folder=dst/group;folder.mkdir(exist_ok=True)
  file=src/(docname+'.pdf')
  with f.open(file) as doc:
   for key,box in boxes.items():
    clip=[x+box[0]/2,y+box[1]/2,x+box[2]/2,y+box[3]/2]
    doc[page-1].get_pixmap(dpi=400,clip=f.Rect(clip)).save(folder/(key+'.png'))
    details[group+'/'+key]=dict(url=urls[url],page=page,points=clip,sha256=hashlib.sha256(file.read_bytes()).hexdigest())
 folder=dst/'06_Dubreuil';folder.mkdir(exist_ok=True)
 for n in (3,4):
  file=src/f'Dubreuil{n}.jpg'
  im=Image.open(file)
  assert im.size==((2100,1314) if n==3 else (2100,1156)),im.size
  for k,b in dub.items():
   if k[3]==str(n):
    im.crop(b).save(folder/(k+'.png'))
    details['06_Dubreuil/'+k]=dict(url=urls[5],figure=n,pixels=b,sha256=hashlib.sha256(file.read_bytes()).hexdigest())
 (dst/'sources.json').write_text(json.dumps(details,indent=2))
 print(len(details))
if __name__=='__main__':main(Path(sys.argv[1]),Path(sys.argv[2]))
