import Markdown from 'react-markdown';
import remarkGfm from 'remark-gfm';

const COMPLEMENTOS = [remarkGfm];
// Los enlaces y las imágenes no se muestran: el texto lo escribe un modelo y podría llevar a sitios ajenos.
const NO_PERMITIDOS = ['a', 'img'];

export default function Respuesta({ texto }) {
    return (
        <div className="pl-markdown">
            <Markdown remarkPlugins={COMPLEMENTOS} disallowedElements={NO_PERMITIDOS} unwrapDisallowed>{texto}</Markdown>
        </div>
    );
}
