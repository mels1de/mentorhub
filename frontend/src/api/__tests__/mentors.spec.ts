import axios from 'axios'
import { describe, expect, it, vi } from 'vitest'

import { http } from '../http'
import { uploadAvatar } from '../mentors'

describe('uploadAvatar', () => {
  it('sends the file to storage with the signed headers, then confirms it', async () => {
    const headers = { 'Content-Type': 'image/png' }
    const upload = { upload_id: 'up1', url: 'https://s3.test/put', headers }
    const post = vi.spyOn(http, 'post').mockResolvedValue({ data: upload })
    const put = vi.spyOn(axios, 'put').mockResolvedValue({})
    const confirm = vi.spyOn(http, 'put').mockResolvedValue({ data: { id: 'm1' } })
    const file = new File(['data'], 'a.png', { type: 'image/png' })

    await uploadAvatar(file)

    expect(post).toHaveBeenCalledWith('/mentors/me/avatar/upload', {
      content_type: 'image/png',
      content_length: 4,
    })
    expect(put.mock.calls[0]!.slice(0, 2)).toEqual(['https://s3.test/put', file])
    expect(put.mock.calls[0]![2]!.headers).toEqual(headers)
    expect(confirm).toHaveBeenCalledWith('/mentors/me/avatar', { upload_id: 'up1' })
  })
})
